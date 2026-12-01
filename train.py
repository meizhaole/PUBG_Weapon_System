"""C 负责训练、评估并保存模型流水线与输入列清单。"""

from audio_features import FeatureSet


def train(feature_set: FeatureSet = "basic") -> None:
    """以课程数据完整的 weapon 标签训练，保存模型和评估结果。"""
    raise NotImplementedError("C 的模型训练尚未接入。")


if __name__ == "__main__":
    try:
        train()
    except NotImplementedError as error:
        raise SystemExit(str(error)) from error
