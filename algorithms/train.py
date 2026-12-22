"""训练集内三折选参/选模型，锁定模型后一次性评估独立测试集。"""

import argparse
import hashlib
import json
import platform
import time
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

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
from sklearn.preprocessing import PowerTransformer, StandardScaler
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

from .audio_features import (
    BASIC_FEATURE_COLUMNS,
    FeatureSet,
    feature_extractor_signature,
)
from .distance_labels import DISTANCE_LABELS

MFCC_COLUMNS = tuple(f"mfcc_{i:02d}_{s}" for i in range(1, 14) for s in ("mean", "std"))
COURSE_LABELS = frozenset(
    [
        "ak",
        "aug",
        "awm",
        "dbs",
        "deagle",
        "dp",
        "g36c",
        "gro",
        "k2",
        "kar",
        "m16",
        "m24",
        "m249",
        "m4",
        "mini",
        "mk",
        "nogun",
        "p18c",
        "p1911",
        "p90",
        "p92",
        "pp",
        "pump",
        "qbu",
        "qbz",
        "r1895",
        "r45",
        "s12k",
        "scar",
        "sks",
        "slr",
        "tomy",
        "ump",
        "uzi",
        "vec",
        "verl",
        "vss",
        "win",
    ]
)

ROOT = Path(__file__).resolve().parents[1]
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


def distance_rows(frame):
    """只保留有距离标注的枪声；保留源表行号以供复查。"""
    if "distance_label" not in frame or "weapon" not in frame:
        raise ValueError("距离训练需要 weapon 和 distance_label 列")
    rows = frame.loc[frame.weapon.ne("nogun") & frame.distance_label.notna()]
    unknown = set(rows.distance_label) - set(DISTANCE_LABELS)
    if unknown:
        raise ValueError(f"未知距离档位：{sorted(unknown)}")
    return rows


def run(
    train_path,
    test_path,
    output,
    source="course_csv",
    group_column=None,
    feature_set=None,
    extractor_config=None,
    target="weapon",
):
    started = time.time()
    if source not in ("course_csv", "audio_reextracted"):
        raise ValueError("未知的训练数据来源")
    if target not in ("weapon", "distance_label"):
        raise ValueError("未知的分类目标")
    distance = target == "distance_label"
    output = Path(output)
    if distance and output.resolve() in (
        ROOT,
        ROOT / "outputs/formal",
        ROOT / "outputs/course_baseline",
    ):
        raise ValueError("请将距离模型输出到独立目录，避免覆盖武器模型")
    train_data = Path(train_path).read_bytes()
    test_data = Path(test_path).read_bytes()
    train_digest = hashlib.sha256(train_data).hexdigest()
    test_digest = hashlib.sha256(test_data).hexdigest()
    if train_digest == test_digest:
        raise ValueError("训练集与测试集内容相同，请提供独立的测试集")
    formal = source == "audio_reextracted"
    extractor_digest = feature_extractor_signature() if formal else None
    manifest_set = None
    if formal:
        if not isinstance(extractor_config, dict) or (
            extractor_config.get("feature_set") not in ("basic", "basic_mfcc")
            or extractor_config.get("train_sha256") != train_digest
            or extractor_config.get("test_sha256") != test_digest
        ):
            raise ValueError("特征表与批量提取清单不匹配：请使用 --extractor-config")
        if extractor_config.get("extractor_sha256") != extractor_digest:
            raise ValueError("提取清单中的提取器与当前版本不同，请重新批量提取")
        manifest_set = extractor_config["feature_set"]
        if feature_set == "basic_mfcc" and manifest_set == "basic":
            raise ValueError("特征提取清单只包含 basic，请重新提取 basic_mfcc")
    tr = pd.read_csv(BytesIO(train_data))
    te = pd.read_csv(BytesIO(test_data))
    train_total, test_total = len(tr), len(te)
    if distance:
        tr, te = distance_rows(tr), distance_rows(te)
    validate_table(tr, BASIC_FEATURE_COLUMNS)
    validate_table(te, BASIC_FEATURE_COLUMNS)
    y = tr[target].astype(str)
    truth = te[target].astype(str)
    labels = sorted(y.unique())
    test_labels = set(truth)
    if distance:
        for name, actual in (("训练集", set(labels)), ("测试集", test_labels)):
            missing = [label for label in DISTANCE_LABELS if label not in actual]
            if missing:
                raise ValueError(f"{name}缺少距离档位：{', '.join(missing)}")
        labels = list(DISTANCE_LABELS)
    elif formal:
        for name, actual in (("训练集", set(labels)), ("测试集", test_labels)):
            if actual != COURSE_LABELS:
                missing = ", ".join(sorted(COURSE_LABELS - actual)) or "无"
                unknown = ", ".join(sorted(actual - COURSE_LABELS)) or "无"
                raise ValueError(
                    f"{name}须包含课程 38 类。缺少 {missing}。未知 {unknown}。"
                )
    elif test_labels - set(labels):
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
        {"row_index": tr.index, target: y, "validation_fold": assignments}
    )
    if "filename" in tr:
        fold_table["filename"] = tr.filename
    if groups is not None:
        fold_table["source_group"] = groups
    feature_sets = {"basic": list(BASIC_FEATURE_COLUMNS)}
    if feature_set != "basic" or manifest_set == "basic_mfcc":
        if all(c in tr and c in te for c in MFCC_COLUMNS):
            feature_sets["basic_mfcc"] = list(BASIC_FEATURE_COLUMNS + MFCC_COLUMNS)
        elif manifest_set == "basic_mfcc" or any(
            c.startswith("mfcc_") for c in list(tr.columns) + list(te.columns)
        ):
            raise ValueError("MFCC 列不完整；要求 13 个系数各自的均值与标准差")
    if feature_set is not None:
        if feature_set not in feature_sets:
            raise ValueError("数据缺少所选特征集合")
        feature_sets = {feature_set: feature_sets[feature_set]}
    for columns in feature_sets.values():
        validate_table(tr, columns)
        validate_table(te, columns)
    output.mkdir(parents=True, exist_ok=True)
    fold_table.to_csv(output / "cv_folds.csv", index=False)
    # 白名单选列：文件名、距离、方向和编号永远不会进入 X。
    searches = []
    smallest_fold = min(len(indices) for indices, _ in folds)
    grids = {
        "KNN": (
            Pipeline(
                [("scale", StandardScaler()), ("classifier", KNeighborsClassifier())]
            ),
            {
                "classifier__n_neighbors": [
                    k for k in (3, 5, 9, 15) if k <= smallest_fold
                ]
                or [smallest_fold],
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
    if distance:
        # 每个训练折独立拟合变换，避免用验证样本估计响度等特征的分布。
        grids["SVM"] = (
            Pipeline([("scale", PowerTransformer()), ("classifier", SVC())]),
            {
                "classifier__C": [10, 100, 1000],
                "classifier__gamma": ["scale", 0.003, 0.01, 0.05],
            },
        )
    for current_feature_set, columns in feature_sets.items():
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
    meta = {
        "target": target,
        "model_name": selected_name,
        "feature_set": selected_set,
        "feature_columns": selected_columns,
        "source": source,
        "selection": "maximum training-only 3-fold macro F1",
        "cv_macro_f1": selected_search.best_score_,
        "best_params": selected_search.best_params_,
        "labels": labels,
        "extractor_config": extractor_config,
        "extractor_sha256": extractor_digest,
        "train_sha256": train_digest,
        "test_sha256": test_digest,
        "versions": {
            "python": platform.python_version(),
            "sklearn": sklearn.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
    }
    results = []
    for name, evaluated_feature_set, columns, search in searches:
        prediction = search.predict(te[columns])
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
        predictions = pd.DataFrame({target: truth, "prediction": prediction})
        if distance and "filename" in te:
            predictions.insert(0, "filename", te.filename)
        predictions.to_csv(output / f"{name}_predictions.csv", index=False)
        normalized = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
        fig, ax = plt.subplots(figsize=(7, 6) if distance else (14, 12))
        im = ax.imshow(normalized, vmin=0, vmax=1, cmap="Blues")
        ax.set(
            xticks=range(len(labels)),
            yticks=range(len(labels)),
            xticklabels=labels,
            yticklabels=labels,
            xlabel="Predicted label",
            ylabel="True label",
            title=f"Distance | {name} | test n={len(te)}"
            if distance
            else f"{name} | test n={len(te)} | row-normalized confusion",
        )
        plt.setp(ax.get_xticklabels(), rotation=0 if distance else 90)
        ax.tick_params(labelsize=10 if distance else 8)
        for i, j in zip(*np.nonzero(cm)):
            ax.text(
                j,
                i,
                str(cm[i, j]),
                ha="center",
                va="center",
                fontsize=11 if distance else 6,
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
        "target": target,
        "train_rows": len(tr),
        "test_rows": len(te),
        "train_excluded": train_total - len(tr),
        "test_excluded": test_total - len(te),
        "labels": labels,
        "train_counts": y.value_counts().reindex(labels).to_dict(),
        "test_counts": truth.value_counts().reindex(labels).to_dict(),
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
    if distance:
        counts = tr.groupby("weapon").distance_label.nunique()
        audit["weapons_with_all_distances"] = sorted(
            counts[counts == len(labels)].index
        )
    save_json(output / "data_audit.json", audit)
    model_dir.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=model_dir) as directory:
        staging = Path(directory)
        model_path = staging / "best_model.joblib"
        metadata_path = staging / "feature_columns.json"
        joblib.dump(selected_search.best_estimator_, model_path)
        meta["model_sha256"] = sha256(model_path)
        save_json(metadata_path, meta)
        model_path.replace(model_dir / model_path.name)
        metadata_path.replace(model_dir / metadata_path.name)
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
    p.add_argument("--target", choices=["weapon", "distance_label"], default="weapon")
    p.add_argument("--train", type=Path)
    p.add_argument("--test", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--source", choices=["course_csv", "audio_reextracted"])
    p.add_argument(
        "--group-column", help="仅接受经人工确认的原始录音来源组；不把样本编号当作来源"
    )
    p.add_argument("--feature-set", choices=["basic", "basic_mfcc"])
    p.add_argument(
        "--extractor-config", type=Path, help="批量提取生成的清单 JSON；正式训练必填"
    )
    args = p.parse_args()
    distance_task = args.target == "distance_label"
    source = args.source or ("audio_reextracted" if distance_task else "course_csv")
    if source == "audio_reextracted":
        tables = ROOT / "outputs/features"
        suffix = "basic_mfcc.csv"
        if not args.extractor_config and not args.train and not args.test:
            args.extractor_config = tables / "feature_config.json"
    else:
        tables = ROOT / "data"
        suffix = "selected_features.csv"
    default_output = "distance" if distance_task else "course_baseline"
    if distance_task and source == "course_csv":
        default_output = "distance_baseline"
    config = (
        json.loads(args.extractor_config.read_text(encoding="utf-8"))
        if args.extractor_config
        else None
    )
    run(
        args.train or tables / f"train_{suffix}",
        args.test or tables / f"test_{suffix}",
        args.output or ROOT / "outputs" / default_output,
        source,
        args.group_column,
        args.feature_set,
        config,
        target=args.target,
    )
