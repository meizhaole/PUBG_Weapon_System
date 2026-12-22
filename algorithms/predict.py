"""兼容 A 的 PredictionResult；label 始终保留原始课程标签。"""

import hashlib
import json
import logging
from io import BytesIO
from pathlib import Path
from typing import NotRequired, TypedDict

import joblib
import numpy as np
import pandas as pd

from .audio_features import extract_features, feature_extractor_signature
from .distance_labels import DISTANCE_LABELS, format_distance

ROOT = Path(__file__).resolve().parents[1]
PREDICTION_PENDING = "C 的正式预测尚未接入。"
LOGGER = logging.getLogger(__name__)


class PredictionResult(TypedDict):
    ok: bool
    label: str | None
    confidence: float | None
    model_name: str | None
    error: str | None
    distance_label: NotRequired[str]
    distance_text: NotRequired[str]


class _PredictionError(ValueError):
    """可返回给调用方的预测错误。"""


def _load(target="weapon"):
    models = ROOT / "models"
    if target == "distance_label":
        models = models / "distance"
    try:
        meta_text = (models / "feature_columns.json").read_text(encoding="utf-8")
        model_bytes = (models / "best_model.joblib").read_bytes()
    except FileNotFoundError as exc:
        # A 的 HTTP 层按这一待接入标识返回 501，保持既有联调契约。
        raise NotImplementedError(PREDICTION_PENDING) from exc
    try:
        meta = json.loads(meta_text)
    except json.JSONDecodeError as exc:
        raise _PredictionError("模型元数据不是有效的 JSON。") from exc
    if not isinstance(meta, dict):
        raise _PredictionError("模型元数据必须是 JSON 对象。")
    # 早期武器模型没有 target，距离模型必须显式标注训练目标。
    if meta.get("target", "weapon") != target:
        raise _PredictionError("模型分类目标与部署位置不一致。")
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
        raise _PredictionError("模型元数据无效：检查模型名、特征集合与有序列名。")
    source = meta.get("source")
    if source == "course_csv":
        raise _PredictionError("课程 CSV 基线不能直接用于现场音频；需先完成同流程训练")
    if source != "audio_reextracted":
        raise _PredictionError("模型元数据缺少正式特征来源，请重新训练和部署。")
    if meta.get("extractor_sha256") != feature_extractor_signature():
        raise _PredictionError(
            "特征提取代码与训练版本不同，请恢复配套版本或重新提取并训练"
        )
    model_sha256 = meta.get("model_sha256")
    if not model_sha256:
        raise _PredictionError("模型元数据缺少模型摘要，请重新导出并成对部署。")
    if hashlib.sha256(model_bytes).hexdigest() != model_sha256:
        raise _PredictionError("模型文件与元数据的摘要不一致，请成对部署。")
    try:
        model = joblib.load(BytesIO(model_bytes))
    except Exception as exc:
        raise _PredictionError("无法加载正式模型，请重新导出并成对部署。") from exc
    if not callable(getattr(model, "predict", None)):
        raise _PredictionError("正式模型未提供预测接口。")
    if hasattr(model, "feature_names_in_") and list(model.feature_names_in_) != columns:
        raise _PredictionError("模型与元数据的特征列顺序不一致。")
    if hasattr(model, "n_features_in_") and model.n_features_in_ != len(columns):
        raise _PredictionError("模型与元数据的特征数量不一致。")
    if target == "distance_label" and (
        meta.get("labels") != list(DISTANCE_LABELS)
        or set(getattr(model, "classes_", ())) != set(DISTANCE_LABELS)
    ):
        raise _PredictionError("距离模型与约定的六个档位不一致。")
    return model, meta


def is_prediction_available(target="weapon") -> bool:
    """检查当前部署的正式模型是否可读取并通过配对校验。"""
    try:
        _load(target)
    except Exception:  # noqa: BLE001 - 状态探测将模型错误视为不可用
        return False
    return True


def _predict_label(model, meta, features):
    columns = meta["feature_columns"]
    missing = [c for c in columns if c not in features]
    if missing:
        raise _PredictionError(f"特征缺列：{', '.join(missing)}")
    row = pd.DataFrame([[features[c] for c in columns]], columns=columns)
    if not np.isfinite(row.to_numpy()).all():
        raise _PredictionError("特征数值无效")
    label = str(model.predict(row)[0])
    if not label.strip():
        raise _PredictionError("模型返回空标签")
    return label, row


def predict_mp3(audio_path: str) -> PredictionResult:
    result: PredictionResult = {
        "ok": False,
        "label": None,
        "confidence": None,
        "model_name": None,
        "error": None,
    }
    try:
        if not Path(audio_path).is_file():
            raise _PredictionError("找不到 MP3 文件。")
        if (
            Path(audio_path).suffix.lower() != ".mp3"
            or Path(audio_path).stat().st_size == 0
        ):
            raise _PredictionError("请选择非空的 MP3 文件。")
        model, meta = _load()
        distance_model = None
        feature_set = meta["feature_set"]
        if (ROOT / "models/distance").is_dir():
            try:
                distance_model, distance_meta = _load("distance_label")
                # basic_mfcc 包含全部基础特征，两项预测共用一次提取。
                if distance_meta["feature_set"] == "basic_mfcc":
                    feature_set = "basic_mfcc"
            except Exception:
                LOGGER.warning("距离模型不可用，仅识别武器。", exc_info=True)
        try:
            features = extract_features(audio_path, feature_set)
        except (OSError, ValueError) as exc:
            raise _PredictionError("无法读取或提取 MP3 特征，请检查音频文件。") from exc
        label, row = _predict_label(model, meta, features)
        confidence = (
            float(model.predict_proba(row)[0][list(model.classes_).index(label)])
            if hasattr(model, "predict_proba")
            else None
        )
        if confidence is not None and (
            not np.isfinite(confidence) or not 0 <= confidence <= 1
        ):
            raise _PredictionError("模型概率无效")
        result.update(
            ok=True, label=label, confidence=confidence, model_name=meta["model_name"]
        )
        if label != "nogun" and distance_model is not None and features["rms_mean"] > 0:
            try:
                tier, _ = _predict_label(distance_model, distance_meta, features)
                result.update(distance_label=tier, distance_text=format_distance(tier))
            except Exception:
                LOGGER.warning("距离估计失败，仅返回武器结果。", exc_info=True)
    except NotImplementedError as exc:
        result["error"] = (
            PREDICTION_PENDING
            if str(exc) == PREDICTION_PENDING
            else "B 的特征提取尚未接入，请完成同流程训练后再识别。"
        )
    except _PredictionError as exc:
        if exc.__cause__ is not None:
            LOGGER.debug("正式预测请求失败", exc_info=True)
        result["error"] = str(exc)
    except Exception:
        LOGGER.exception("正式预测发生异常")
        result["error"] = "正式预测失败，请检查音频和模型配置。"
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
