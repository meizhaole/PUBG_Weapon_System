"""兼容 A 的 PredictionResult；label 始终保留原始课程标签。"""

import hashlib
import json
from pathlib import Path
from typing import TypedDict

import joblib
import numpy as np
import pandas as pd

from audio_features import extract_features

ROOT = Path(__file__).resolve().parent


class PredictionResult(TypedDict):
    ok: bool
    label: str | None
    confidence: float | None
    model_name: str | None
    error: str | None


def _load():
    try:
        meta = json.loads(
            (ROOT / "models/feature_columns.json").read_text(encoding="utf-8")
        )
    except FileNotFoundError as exc:
        # A 的 HTTP 层按这一待接入标识返回 501，保持既有联调契约。
        raise NotImplementedError("C 的正式预测尚未接入。") from exc
    columns = meta.get("feature_columns")
    if (
        not isinstance(meta.get("model_name"), str)
        or not meta["model_name"].strip()
        or meta.get("feature_set") not in ("basic", "basic_mfcc")
        or not isinstance(columns, list)
        or not columns
        or any(not isinstance(c, str) or not c for c in columns)
        or len(set(columns)) != len(columns)
    ):
        raise ValueError("模型元数据无效：检查模型名、特征集合与有序列名。")
    if meta.get("source") == "course_csv":
        raise ValueError("课程 CSV 基线不能直接用于现场音频；需先完成同流程训练")
    import audio_features

    if (
        meta.get("extractor_sha256")
        and hashlib.sha256(Path(audio_features.__file__).read_bytes()).hexdigest()
        != meta["extractor_sha256"]
    ):
        raise ValueError("特征提取代码与训练版本不同，请恢复配套版本或重新提取并训练")
    model = joblib.load(ROOT / "models/best_model.joblib")
    if hasattr(model, "feature_names_in_") and list(model.feature_names_in_) != columns:
        raise ValueError("模型与元数据的特征列顺序不一致。")
    if hasattr(model, "n_features_in_") and model.n_features_in_ != len(columns):
        raise ValueError("模型与元数据的特征数量不一致。")
    return model, meta


def predict_mp3(audio_path: str) -> PredictionResult:
    result = {
        "ok": False,
        "label": None,
        "confidence": None,
        "model_name": None,
        "error": None,
    }
    try:
        if not Path(audio_path).is_file():
            raise ValueError("找不到 MP3 文件。")
        if (
            Path(audio_path).suffix.lower() != ".mp3"
            or Path(audio_path).stat().st_size == 0
        ):
            raise ValueError("请选择非空的 MP3 文件。")
        model, meta = _load()
        features = extract_features(audio_path, meta["feature_set"])
        missing = [c for c in meta["feature_columns"] if c not in features]
        if missing:
            raise ValueError(f"特征缺列：{', '.join(missing)}")
        row = pd.DataFrame(
            [[features[c] for c in meta["feature_columns"]]],
            columns=meta["feature_columns"],
        )
        if not np.isfinite(row.to_numpy()).all():
            raise ValueError("特征数值无效")
        label = str(model.predict(row)[0])
        if not label.strip():
            raise ValueError("模型返回空标签")
        confidence = (
            float(model.predict_proba(row)[0][list(model.classes_).index(label)])
            if hasattr(model, "predict_proba")
            else None
        )
        if confidence is not None and (
            not np.isfinite(confidence) or not 0 <= confidence <= 1
        ):
            raise ValueError("模型概率无效")
        result.update(
            ok=True, label=label, confidence=confidence, model_name=meta["model_name"]
        )
    except NotImplementedError as exc:
        result["error"] = (
            "C 的正式预测尚未接入。"
            if str(exc) == "C 的正式预测尚未接入。"
            else "B 的特征提取尚未接入，请完成同流程训练后再识别。"
        )
    except Exception as exc:  # noqa: BLE001 - 跨模块边界将解码/模型加载失败转为接口错误
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def mock_prediction() -> PredictionResult:
    return {
        "ok": True,
        "label": "m4",
        "confidence": None,
        "model_name": "mock",
        "error": None,
    }


if __name__ == "__main__":
    import sys

    print(json.dumps(predict_mp3(sys.argv[1]), ensure_ascii=False, indent=2))
