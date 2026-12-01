"""A 负责 Streamlit 界面和联调入口。"""

from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from audio_features import plot_audio
from predict import PredictionResult, mock_prediction, predict_mp3
from weapon_manager import WeaponManager


def emit_debug(message: str) -> None:
    st.session_state.debug_messages.append(message)


def show_prediction(result: PredictionResult, manager: WeaponManager) -> None:
    if not result["ok"]:
        st.error(result["error"])
        emit_debug("预测接口返回失败")
        return

    label = result["label"]
    if label is None:
        st.error("预测接口未返回标签。")
        emit_debug("预测结果缺少标签")
        return

    if result["model_name"] == "mock":
        st.info("模拟结果，固定返回 m4。")

    st.write("预测标签", label)
    if label == "nogun":
        st.info("未识别到枪声。")
    else:
        weapon = manager.get_weapon_by_label(label)
        st.write(weapon.weapon_name if weapon else "武器库暂无资料。")
    emit_debug(f"收到 {result['model_name']} 的预测结果")


def show_audio_plots(audio_path: str) -> None:
    try:
        waveform, spectrum = plot_audio(audio_path)
    except (OSError, ValueError, NotImplementedError) as error:
        st.warning(str(error))
        emit_debug("绘图接口未返回图形")
        return

    from matplotlib import pyplot as plt

    try:
        st.pyplot(waveform)
        st.pyplot(spectrum)
    finally:
        plt.close(waveform)
        plt.close(spectrum)


def main() -> None:
    st.title("音频识别三人联调")
    st.session_state.setdefault("debug_messages", [])
    st.session_state.debug_messages.clear()
    manager = WeaponManager()

    mode = st.radio("运行方式", ["模拟联调", "正式预测"], horizontal=True)
    if mode == "模拟联调":
        if st.button("运行模拟识别"):
            show_prediction(mock_prediction(), manager)
    else:
        uploaded = st.file_uploader("选择 MP3 文件", type=["mp3"])
        if uploaded is not None and st.button("运行正式预测"):
            st.audio(uploaded.getvalue(), format="audio/mpeg")
            with TemporaryDirectory() as directory:
                audio_path = Path(directory) / "uploaded.mp3"
                audio_path.write_bytes(uploaded.getvalue())
                show_audio_plots(str(audio_path))
                show_prediction(predict_mp3(str(audio_path)), manager)

    with st.sidebar.expander("调试记录"):
        for message in st.session_state.debug_messages:
            st.text(message)


if __name__ == "__main__":
    main()
