"""训练集内三折选参/选模型，锁定模型后一次性评估独立测试集。"""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from audio_features import BASIC_FEATURE_COLUMNS, FeatureSet

MFCC_COLUMNS = tuple(f"mfcc_{i:02d}_{s}" for i in range(1, 14) for s in ("mean", "std"))

ROOT = Path(__file__).resolve().parent
SEED = 2026


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_table(frame, columns):
    if frame.empty or "weapon" not in frame or frame.weapon.isna().any():
        raise ValueError("数据为空或 weapon 标签缺失")
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"缺少声学特征：{sorted(missing)}")
    values = frame[list(columns)].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("声学特征含空值或非有限值")


def run(
    train_path,
    test_path,
    output,
    source="course_csv",
    group_column=None,
    feature_set=None,
    extractor_config=None,
):
    started = time.time()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    tr, te = pd.read_csv(train_path), pd.read_csv(test_path)
    validate_table(tr, BASIC_FEATURE_COLUMNS)
    validate_table(te, BASIC_FEATURE_COLUMNS)
    y = tr.weapon.astype(str)
    labels = sorted(y.unique())
    if set(te.weapon.astype(str)) - set(labels):
        raise ValueError("测试集出现训练集未包含的类别")
    if y.value_counts().min() < 3:
        raise ValueError("每类至少需要三个训练样本进行三折验证")
    groups = None
    if group_column:
        if (
            group_column not in tr
            or group_column not in te
            or tr[group_column].isna().any()
            or te[group_column].isna().any()
        ):
            raise ValueError("分组列不存在或缺失")
        groups = tr[group_column].astype(str)
        if set(groups) & set(te[group_column].astype(str)):
            raise ValueError("训练和测试存在同源组交叉；需按来源重新划分")
        splitter = StratifiedGroupKFold(3, shuffle=True, random_state=SEED)
    else:
        splitter = StratifiedKFold(3, shuffle=True, random_state=SEED)
    folds = list(splitter.split(tr, y, groups))
    for fit_idx, val_idx in folds:
        if set(y.iloc[fit_idx]) != set(labels) or set(y.iloc[val_idx]) != set(labels):
            raise ValueError("某验证折缺少类别，需增加样本或调整分组")
    assignments = np.full(len(tr), -1)
    for fold, (_, val_idx) in enumerate(folds):
        assignments[val_idx] = fold
    fold_table = pd.DataFrame(
        {"row_index": tr.index, "weapon": y, "validation_fold": assignments}
    )
    if "filename" in tr:
        fold_table["filename"] = tr.filename
    if groups is not None:
        fold_table["source_group"] = groups
    fold_table.to_csv(output / "cv_folds.csv", index=False)
    feature_sets = {"basic": list(BASIC_FEATURE_COLUMNS)}
    if all(c in tr and c in te for c in MFCC_COLUMNS):
        feature_sets["basic_mfcc"] = list(BASIC_FEATURE_COLUMNS + MFCC_COLUMNS)
    elif any(c.startswith("mfcc_") for c in list(tr.columns) + list(te.columns)):
        raise ValueError("MFCC 列不完整；要求 13 个系数各自的均值与标准差")
    if feature_set is not None:
        if feature_set not in feature_sets:
            raise ValueError("数据缺少所选特征集合")
        feature_sets = {feature_set: feature_sets[feature_set]}
    if source == "audio_reextracted" and not extractor_config:
        raise ValueError("正式模型必须提供 B 的特征配置 JSON：--extractor-config")
    # 白名单选列：文件名、距离、方向和编号永远不会进入 X。
    searches = []
    grids = {
        "KNN": (
            Pipeline(
                [("scale", StandardScaler()), ("classifier", KNeighborsClassifier())]
            ),
            {
                "classifier__n_neighbors": [3, 5, 9, 15],
                "classifier__weights": ["uniform", "distance"],
                "classifier__p": [1, 2],
            },
        ),
        "RandomForest": (
            Pipeline(
                [
                    (
                        "classifier",
                        RandomForestClassifier(
                            n_estimators=200, random_state=SEED, n_jobs=1
                        ),
                    )
                ]
            ),
            {
                "classifier__max_depth": [None, 20],
                "classifier__min_samples_leaf": [1, 2],
                "classifier__max_features": ["sqrt", 0.5],
            },
        ),
    }
    for current_feature_set, columns in feature_sets.items():
        validate_table(tr, columns)
        validate_table(te, columns)
        for model_name, (pipeline, grid) in grids.items():
            name = f"{model_name}_{current_feature_set}"
            print(f"TRAIN {name}", flush=True)
            search = GridSearchCV(
                pipeline,
                grid,
                cv=folds,
                scoring="f1_macro",
                refit=True,
                n_jobs=2,
                error_score="raise",
                return_train_score=False,
            )
            with threadpool_limits(limits=1):
                search.fit(tr[columns], y)
            pd.DataFrame(search.cv_results_).to_csv(
                output / f"{name}_cv.csv", index=False
            )
            searches.append((name, current_feature_set, columns, search))
    # 先使用训练 CV 锁定演示模型，测试指标不参与挑选。
    winner = max(searches, key=lambda item: item[3].best_score_)
    selected_name, selected_set, selected_columns, selected_search = winner
    model_dir = output / "models"
    model_dir.mkdir(exist_ok=True)
    model_path = model_dir / "best_model.joblib"
    joblib.dump(selected_search.best_estimator_, model_path)
    import audio_features

    meta = {
        "model_name": selected_name,
        "model_sha256": sha256(model_path),
        "feature_set": selected_set,
        "feature_columns": selected_columns,
        "source": source,
        "selection": "maximum training-only 3-fold macro F1",
        "cv_macro_f1": selected_search.best_score_,
        "best_params": selected_search.best_params_,
        "labels": labels,
        "extractor_config": extractor_config,
        "extractor_sha256": sha256(audio_features.__file__)
        if source == "audio_reextracted"
        else None,
        "train_sha256": sha256(train_path),
        "test_sha256": sha256(test_path),
        "versions": {
            "python": platform.python_version(),
            "sklearn": sklearn.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
    }
    save_json(model_dir / "feature_columns.json", meta)
    results = []
    for name, evaluated_feature_set, columns, search in searches:
        prediction = search.predict(te[columns])
        truth = te.weapon.astype(str)
        precision, recall, f1, _ = precision_recall_fscore_support(
            truth, prediction, labels=labels, average="macro", zero_division=0
        )
        row = {
            "experiment": name,
            "feature_set": evaluated_feature_set,
            "n_features": len(columns),
            "accuracy": accuracy_score(truth, prediction),
            "macro_precision": precision,
            "macro_recall": recall,
            "macro_f1": f1,
            "cv_macro_f1": search.best_score_,
            "selected_for_demo": name == selected_name,
            "best_params": json.dumps(search.best_params_),
        }
        results.append(row)
        cm = confusion_matrix(truth, prediction, labels=labels)
        pd.DataFrame(cm, index=labels, columns=labels).to_csv(
            output / f"{name}_confusion.csv"
        )
        pd.DataFrame(
            classification_report(
                truth, prediction, labels=labels, output_dict=True, zero_division=0
            )
        ).T.to_csv(output / f"{name}_per_class.csv")
        pd.DataFrame({"weapon": truth, "prediction": prediction}).to_csv(
            output / f"{name}_predictions.csv", index=False
        )
        normalized = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
        fig, ax = plt.subplots(figsize=(14, 12))
        im = ax.imshow(normalized, vmin=0, vmax=1, cmap="Blues")
        ax.set(
            xticks=range(len(labels)),
            yticks=range(len(labels)),
            xticklabels=labels,
            yticklabels=labels,
            xlabel="Predicted label",
            ylabel="True label",
            title=f"{name} | test n={len(te)} | row-normalized confusion",
        )
        plt.setp(ax.get_xticklabels(), rotation=90)
        ax.tick_params(labelsize=8)
        for i, j in zip(*np.nonzero(cm)):
            ax.text(
                j,
                i,
                str(cm[i, j]),
                ha="center",
                va="center",
                fontsize=6,
                color="white" if normalized[i, j] > 0.5 else "black",
            )
        fig.colorbar(im, ax=ax, label="Fraction within true class", shrink=0.8)
        fig.tight_layout()
        (output / "figures").mkdir(exist_ok=True)
        fig.savefig(output / "figures" / f"{name}_confusion.png", dpi=160)
        plt.close(fig)
        pairs = sorted(
            [
                (int(cm[i, j]), labels[i], labels[j])
                for i in range(len(labels))
                for j in range(len(labels))
                if i != j and cm[i, j]
            ],
            reverse=True,
        )
        save_json(
            output / f"{name}_top_confusions.json",
            [{"count": n, "true": a, "predicted": b} for n, a, b in pairs[:15]],
        )
        print("RESULT", json.dumps(row), flush=True)
    pd.DataFrame(results).to_csv(output / "metrics.csv", index=False)
    audit = {
        "train_rows": len(tr),
        "test_rows": len(te),
        "labels": labels,
        "train_counts": y.value_counts().sort_index().to_dict(),
        "test_counts": te.weapon.value_counts().sort_index().to_dict(),
        "group_column": group_column,
        "group_status": "explicit source groups supplied"
        if group_column
        else "original recording provenance unconfirmed; sample-level split may overestimate generalization",
        "train_test_identical_feature_rows": len(
            set(map(tuple, tr[list(BASIC_FEATURE_COLUMNS)].to_numpy()))
            & set(map(tuple, te[list(BASIC_FEATURE_COLUMNS)].to_numpy()))
        ),
        "seed": SEED,
        "folds": 3,
        "selection_metric": "macro_f1",
        "source": source,
        "seconds": time.time() - started,
    }
    save_json(output / "data_audit.json", audit)
    print(f"DONE {output} selected={selected_name}", flush=True)
    return results


def train(feature_set: FeatureSet = "basic") -> None:
    """按约定训练选定特征集合的课程 CSV 基线。"""
    if feature_set not in ("basic", "basic_mfcc"):
        raise ValueError("未知特征集合")
    run(
        ROOT / "data/train_selected_features.csv",
        ROOT / "data/test_selected_features.csv",
        ROOT / "outputs/course_baseline",
        feature_set=feature_set,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--train", type=Path, default=ROOT / "data/train_selected_features.csv"
    )
    p.add_argument(
        "--test", type=Path, default=ROOT / "data/test_selected_features.csv"
    )
    p.add_argument("--output", type=Path, default=ROOT / "outputs/course_baseline")
    p.add_argument(
        "--source", choices=["course_csv", "audio_reextracted"], default="course_csv"
    )
    p.add_argument(
        "--group-column", help="仅接受经人工确认的原始录音来源组；不把样本编号当作来源"
    )
    p.add_argument("--feature-set", choices=["basic", "basic_mfcc"])
    p.add_argument(
        "--extractor-config", type=Path, help="B 的提取参数 JSON；正式训练必填"
    )
    args = p.parse_args()
    config = (
        json.loads(args.extractor_config.read_text(encoding="utf-8"))
        if args.extractor_config
        else None
    )
    run(
        args.train,
        args.test,
        args.output,
        args.source,
        args.group_column,
        args.feature_set,
        config,
    )
