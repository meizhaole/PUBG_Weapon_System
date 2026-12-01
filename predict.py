"""C 负责加载正式模型、调用 B 的特征接口并返回预测结果。"""

from pathlib import Path
from typing import TypedDict


class PredictionResult(TypedDict):
    ok: bool
    label: str | None
    confidence: float | None
    model_name: str | None
    error: str | None


def predict_mp3(audio_path: str) -> PredictionResult:
    """返回单个本地 MP3 的预测结果，预期失败通过 error 返回。"""
    if not Path(audio_path).is_file():
        error = "找不到 MP3 文件。"
    else:
        # C 接入已训练的流水线，按模型元数据选择特征集合和列顺序。
        error = "C 的正式预测尚未接入。"

    return {
        "ok": False,
        "label": None,
        "confidence": None,
        "model_name": None,
        "error": error,
    }


def mock_prediction() -> PredictionResult:
    """提供明确标识的模拟结果，用于 A 的界面联调。"""
    return {
        "ok": True,
        "label": "m4",
        "confidence": None,
        "model_name": "mock",
        "error": None,
    }
