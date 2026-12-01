from pathlib import Path
import pandas as pd
from audio_features import extract_features

def extract_directory(audio_dir, output_csv, feature_set="basic", limit=None):
    """提取一个目录的音频特征，写入特征表和失败记录表。"""
    paths = sorted(audio_dir.glob("*.mp3"))
    if not paths:
        raise FileNotFoundError(f"目录中没有 MP3：{audio_dir}")

    rows = []
    errors = []

    for path in paths[:limit]:
        try:
            weapon, distance_label, direction, _ = path.stem.split("_")
            features = extract_features(str(path), feature_set)
        except (OSError, ValueError) as exc:
            errors.append({"filename": path.name, "error": str(exc)})
            continue

        rows.append({
            "filename": path.name,
            "weapon": weapon,
            "distance_label": distance_label,
            "direction": direction,
            **features,
        })

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    error_csv = output_csv.with_suffix(".errors.csv")
    pd.DataFrame(errors, columns=["filename", "error"]).to_csv(error_csv, index=False)

    if not rows:
        raise ValueError(f"没有成功提取的音频，详见 {error_csv}")

    pd.DataFrame(rows).to_csv(output_csv, index=False)
    return len(rows), len(errors)

if __name__ == "__main__":
    audio_root = Path(r"D:\PUBG\原始音频文件")
    output_dir = Path(__file__).resolve().parent / "outputs" / "features"
    feature_set = "basic_mfcc"

    for split in ("train", "test"):
        output_csv = output_dir / f"{split}_{feature_set}.csv"
        succeeded, failed = extract_directory(
            audio_root / f"gun_sound_{split}",
            output_csv,
            feature_set = feature_set,
            limit = None,
        )
        print(split, "成功", succeeded, "失败", failed)