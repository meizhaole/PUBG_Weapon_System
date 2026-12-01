"""B 负责音频读取、绘图和特征提取。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from matplotlib.figure import Figure

FeatureSet = Literal["basic", "basic_mfcc"]

BASIC_FEATURE_COLUMNS = (
    "duration",
    "rms_mean",
    "rms_std",
    "zcr_mean",
    "zcr_std",
    "spectral_centroid_mean",
    "spectral_centroid_std",
    "spectral_bandwidth_mean",
    "spectral_bandwidth_std",
    "spectral_rolloff_mean",
)


def plot_audio(audio_path: str) -> tuple[Figure, Figure]:
    """返回波形图和幅度频谱图，由 A 的界面负责展示。"""
    raise NotImplementedError("B 的音频绘图尚未接入。")


def extract_features(
    audio_path: str, feature_set: FeatureSet = "basic"
) -> dict[str, float]:
    """为批量处理和单条预测提取同一套声学特征。"""
    raise NotImplementedError("B 的音频特征提取尚未接入。")
