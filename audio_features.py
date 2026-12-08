"""B 负责音频读取、绘图和特征提取。"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import librosa
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf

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

def _load_audio(audio_path: str):
    """读取音频，对各声道取平均，返回单声道波形和采样率，文件无法打开时由 open 抛出 OSError，空音频或解码失败时抛出 ValueError。"""
    with open(audio_path,"rb") as audio_file:
        try:
            samples,sample_rate = sf.read(
                audio_file,dtype = "float32",always_2d = True
                )
        except sf.LibsndfileError as exc:
            raise ValueError("音频为空，损坏或无法解码。") from exc
    if len(samples) == 0:
        raise ValueError("音频为空，损坏或无法解码。")
    samples = samples.mean(axis = 1)
    return samples,sample_rate


def _audio_chart_axes(
    audio_path: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    samples, sample_rate = _load_audio(audio_path)
    time_axis = np.arange(len(samples)) / sample_rate
    frequencies = np.fft.rfftfreq(len(samples), d=1 / sample_rate)
    magnitude = np.abs(np.fft.rfft(samples))
    return time_axis, samples, frequencies, magnitude


def _chart_points(
    axis: np.ndarray, values: np.ndarray, max_points: int | None
) -> list[tuple[float, float]]:
    if max_points is not None and len(values) > max_points:
        bucket_count = (max_points - 2) // 2
        last = len(values) - 1
        interior_count = last - 1
        bucket_size = (interior_count + bucket_count - 1) // bucket_count
        indices = [0]
        for start in range(1, last, bucket_size):
            bucket = values[start : min(start + bucket_size, last)]
            low = start + int(bucket.argmin())
            high = start + int(bucket.argmax())
            indices.extend(sorted({low, high}))
        indices.append(last)
        axis, values = axis[indices], values[indices]
    return list(zip(axis.tolist(), values.tolist()))


def get_audio_chart_points(
    audio_path: str, *, max_points: int | None = None
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """返回波形和单边频谱坐标，指定点数上限时保留首尾和各区间的极值。"""
    if max_points is not None and max_points < 4:
        raise ValueError("图表点数上限至少为 4。")
    time_axis, samples, frequencies, magnitude = _audio_chart_axes(audio_path)
    if not np.isfinite(samples).all() or not np.isfinite(magnitude).all():
        raise ValueError("音频图表坐标中出现了非有限数值。")
    waveform = _chart_points(time_axis, samples, max_points)
    spectrum = _chart_points(frequencies, magnitude, max_points)
    return waveform, spectrum


def _plot_waveform(time_axis: np.ndarray, samples: np.ndarray) -> Figure:
    """绘制时域波形并返回图对象。"""
    fig, ax = plt.subplots()
    ax.plot(time_axis, samples, linewidth=0.7)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude")
    ax.set_title("Audio waveform")
    fig.tight_layout()
    return fig


def _plot_spectrum(frequencies: np.ndarray, magnitude: np.ndarray) -> Figure:
    """绘制单边幅度频谱并返回图对象。"""
    fig, ax = plt.subplots()
    ax.plot(frequencies, magnitude, linewidth=0.7)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("FFT magnitude")
    ax.set_title("Single-sided amplitude spectrum")
    fig.tight_layout()
    return fig


def plot_audio(audio_path: str) -> tuple[Figure, Figure]:
    """返回波形图和幅度频谱图，由 A 的界面负责展示。"""
    time_axis, samples, frequencies, magnitude = _audio_chart_axes(audio_path)
    waveform_fig = _plot_waveform(time_axis, samples)
    spectrum_fig = _plot_spectrum(frequencies, magnitude)
    return waveform_fig, spectrum_fig


def _frame_rms(frame):
    """先将一帧的采样值平方，再取平均并开平方，得到该帧的均方根振幅。"""
    return np.sqrt(np.mean(frame ** 2))

def _frame_zcr(frame):
    """返回相邻采样点符号变化的比例，零归入非负一侧，不足两个采样点时返回 0。"""
    if len(frame) < 2:
        return 0.0
    negative = frame < 0
    return np.mean(negative[:-1] != negative[1:])

def _spectral_centroid(frequencies,magnitude):
    total = np.sum(magnitude)
    if total == 0:
        return 0.0
    return ((frequencies * magnitude).sum() / total)

def _spectral_bandwidth(frequencies,magnitude,centroid):
    """按频谱幅度加权，计算频率围绕质心的标准差，单位为 Hz。"""
    total = np.sum(magnitude)
    if total == 0:
        return 0.0
    squared_distances = (frequencies - centroid) ** 2
    weighted_mean = (squared_distances * magnitude).sum() / total
    return np.sqrt(weighted_mean)

def _spectral_rolloff(frequencies,magnitude):
    """返回累计频谱幅度首次达到总幅度 85% 时的频率，单位为 Hz。"""
    cumulative = np.cumsum(magnitude)
    total = cumulative[-1]
    if total == 0:
        return 0.0
    threshold = 0.85 * total
    return frequencies[np.searchsorted(cumulative,threshold,side = "left")]

def _frame_audio(samples,frame_length,hop_length):
    """用指定帧长和帧移切分波形，返回完整帧列表。整段波形短于一帧时在末尾补零，较长波形末尾不足一帧的部分略过。"""
    if len(samples) < frame_length:
        samples = np.pad(samples,(0,frame_length - len(samples)))
    frames = []
    for start in range(0,len(samples) - frame_length + 1,hop_length):
        frames.append(samples[start:start + frame_length])
    return frames

def _summarize_mfcc(mfcc):
    """沿帧维度统计每个 MFCC 系数的均值和标准差。"""
    means = mfcc.mean(axis = 1)
    stds = mfcc.std(axis = 1)
    features = {}
    for index,(mean,std) in enumerate(zip(means,stds),start = 1):
        features[f"mfcc_{index:02d}_mean"] = float(mean)
        features[f"mfcc_{index:02d}_std"] = float(std)
    return features

def extract_features(audio_path: str, feature_set: FeatureSet = "basic") -> dict[str, float]:
    """为批量处理和单条预测提取同一套声学特征。"""

    if feature_set not in ("basic","basic_mfcc"):
        raise ValueError(f"未知的特征集合：{feature_set}")

    frame_length = 2048
    hop_length = 512
    audio_samples, audio_rate = _load_audio(audio_path)
    audio_frames = _frame_audio(audio_samples, frame_length, hop_length)
    frequencies = np.fft.rfftfreq(frame_length, d=1 / audio_rate)
    rms_values = []
    zcr_values = []
    centroid_values = []
    bandwidth_values = []
    rolloff_values = []

    for frame in audio_frames:
        rms_values.append(_frame_rms(frame))
        zcr_values.append(_frame_zcr(frame))
        magnitude = np.abs(np.fft.rfft(frame))
        centroid = _spectral_centroid(frequencies,magnitude)
        centroid_values.append(centroid)
        bandwidth_values.append(_spectral_bandwidth(frequencies,magnitude,centroid))
        rolloff_values.append(_spectral_rolloff(frequencies,magnitude))
    features =  {
        "duration":len(audio_samples) / audio_rate,
        "rms_mean":float(np.mean(rms_values)),
        "rms_std":float(np.std(rms_values)),
        "zcr_mean":float(np.mean(zcr_values)),
        "zcr_std":float(np.std(zcr_values)),
        "spectral_centroid_mean":float(np.mean(centroid_values)),
        "spectral_centroid_std":float(np.std(centroid_values)),
        "spectral_bandwidth_mean":float(np.mean(bandwidth_values)),
        "spectral_bandwidth_std":float(np.std(bandwidth_values)),
        "spectral_rolloff_mean":float(np.mean(rolloff_values)),
    }
    if feature_set == "basic_mfcc":
        mfcc_samples = audio_samples
        if len(audio_samples) < frame_length:
            mfcc_samples = audio_frames[0]

        mfcc = librosa.feature.mfcc(
            y=mfcc_samples,
            sr=audio_rate,
            n_mfcc=13,
            n_fft=frame_length,
            hop_length=hop_length,
            window="hann",
            center=False,
        )
        features.update(_summarize_mfcc(mfcc))
    if not np.isfinite(list(features.values())).all():
        raise ValueError("音频特征中出现了非有限数值。")
    return features


def feature_extractor_signature() -> str:
    """标识解码和特征提取实现，忽略绘图代码与源码换行格式。"""
    feature_functions = (
        "_load_audio",
        "_frame_audio",
        "_frame_rms",
        "_frame_zcr",
        "_spectral_centroid",
        "_spectral_bandwidth",
        "_spectral_rolloff",
        "_summarize_mfcc",
        "extract_features",
    )
    module = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    functions = {
        node.name: node for node in module.body if isinstance(node, ast.FunctionDef)
    }
    signature = "\n".join(
        [repr(BASIC_FEATURE_COLUMNS)]
        + [ast.unparse(functions[name]) for name in feature_functions]
    )
    return hashlib.sha256(signature.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    audio_path = str(
        Path(__file__).resolve().parent
        / "data/gun_sound_v2/gun_sound_test/m4_0m_center_0366.mp3"
    )
    
    from unittest.mock import patch

    import librosa

    samples, sample_rate = _load_audio(audio_path)
    basic = extract_features(audio_path, "basic")
    extended = extract_features(audio_path, "basic_mfcc")

    mfcc_columns = tuple(
        f"mfcc_{index:02d}_{stat}"
        for index in range(1, 14)
        for stat in ("mean", "std")
    )

    assert tuple(basic) == BASIC_FEATURE_COLUMNS
    assert tuple(extended) == BASIC_FEATURE_COLUMNS + mfcc_columns
    assert all(extended[name] == value for name, value in basic.items())
    assert np.isfinite(list(extended.values())).all()
    print("基础版和 MFCC 版字段数", len(basic), len(extended))
