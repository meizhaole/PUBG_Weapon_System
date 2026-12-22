"""核验正式模型交接：批量、单条、部署预测及文件配对。"""

import hashlib
import importlib.metadata as md
import json
import platform
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd

from algorithms import predict
from algorithms.audio_features import extract_features, feature_extractor_signature

ROOT = Path(__file__).resolve().parents[1]
SHA = "9a4dcb64e8b18fd292c7529c5907a99123e5a585"


def main():
    out = ROOT / "outputs/formal"
    meta = json.loads((out / "models/feature_columns.json").read_text(encoding="utf-8"))
    assert meta["source"] == "audio_reextracted"
    assert meta["extractor_sha256"] == feature_extractor_signature()
    assert (
        meta["model_sha256"]
        == hashlib.sha256((out / "models/best_model.joblib").read_bytes()).hexdigest()
    )
    features = ROOT / "outputs/features"
    manifest = json.loads(
        (features / "feature_config.json").read_text(encoding="utf-8")
    )
    assert manifest == meta["extractor_config"], "特征清单与模型元数据不一致"
    for split in ("train", "test"):
        table_path = features / f"{split}_basic_mfcc.csv"
        with table_path.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        assert digest == manifest[f"{split}_sha256"], f"{table_path.name} 摘要不匹配"
    columns = meta["feature_columns"]
    table = pd.read_csv(features / "test_basic_mfcc.csv")
    filename = "m4_0m_center_0366.mp3"
    expected_label = "m4"
    selected = table[table.filename == filename]
    assert len(selected) == 1
    row = selected.iloc[0]
    assert row.weapon == expected_label, (
        f"{filename} 标签应为 {expected_label}，实际为 {row.weapon}"
    )
    audio = ROOT / "data/gun_sound_v2/gun_sound_test" / filename
    single = extract_features(str(audio), meta["feature_set"])
    batch_values = row[columns].to_numpy(dtype=float)
    single_values = np.array([single[c] for c in columns])
    mfcc = np.array([column.startswith("mfcc_") for column in columns])
    np.testing.assert_allclose(
        single_values[~mfcc], batch_values[~mfcc], rtol=1e-8, atol=1e-8
    )
    # MFCC 输入为 float32，不同机器的计算允许一个相对机器精度的误差。
    mfcc_precision = np.finfo(np.float32).eps
    np.testing.assert_allclose(
        single_values[mfcc],
        batch_values[mfcc],
        rtol=mfcc_precision,
        atol=mfcc_precision,
    )
    model = joblib.load(out / "models/best_model.joblib")
    batch_label = str(model.predict(pd.DataFrame([batch_values], columns=columns))[0])
    single_label = str(model.predict(pd.DataFrame([single_values], columns=columns))[0])
    with TemporaryDirectory() as directory:
        deployment = Path(directory)
        models = deployment / "models"
        models.mkdir()
        for name in ("best_model.joblib", "feature_columns.json"):
            shutil.copy2(out / "models" / name, models / name)
        with patch.object(predict, "ROOT", deployment):
            result = predict.predict_mp3(str(audio))
            assert result["ok"], result
            assert predict.is_prediction_available()
    assert result["label"] == batch_label == single_label == expected_label, (
        f"预期 {expected_label}，批量 {batch_label}，单条 {single_label}，部署 {result['label']}"
    )
    counts = {}
    for split in ("train", "test"):
        frame = pd.read_csv(features / f"{split}_basic_mfcc.csv")
        failures = pd.read_csv(features / f"{split}_basic_mfcc.errors.csv")
        counts[split] = {
            "success": len(frame),
            "failed": len(failures),
            "classes": frame.weapon.nunique(),
            "minimum_class_samples": int(frame.weapon.value_counts().min()),
        }
        assert frame.weapon.nunique() == 38
    assert counts["train"]["success"] == 1317 and counts["test"]["success"] == 878
    assert counts["train"]["minimum_class_samples"] >= 3
    versions = {
        name: md.version(name)
        for name in [
            "numpy",
            "pandas",
            "scikit-learn",
            "librosa",
            "soundfile",
            "joblib",
            "matplotlib",
            "scipy",
        ]
    }
    summary = {
        "git_commit": SHA,
        "python": platform.python_version(),
        "versions": versions,
        "counts": counts,
        "sample": {
            "filename": filename,
            "true_label": str(row.weapon),
            "batch_prediction": batch_label,
            "single_prediction": single_label,
            "predict_mp3": result,
            "maximum_feature_absolute_error": float(
                np.max(np.abs(single_values - batch_values))
            ),
            "consistent": True,
        },
        "source_groups": "unconfirmed; sample-level stratified training CV; no claim of cross-recording independence",
        "extractor_sha256": meta["extractor_sha256"],
        "model_sha256": meta["model_sha256"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
