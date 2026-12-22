import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from .audio_features import extract_features, feature_extractor_signature

ROOT = Path(__file__).resolve().parents[1]


def extract_directory(audio_dir, output_csv, feature_set="basic", limit=None):
    """提取一个目录的音频特征，写入特征表和失败记录表。"""
    output_csv.unlink(missing_ok=True)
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

        rows.append(
            {
                "filename": path.name,
                "weapon": weapon,
                "distance_label": distance_label,
                "direction": direction,
                **features,
            }
        )

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    error_csv = output_csv.with_suffix(".errors.csv")
    pd.DataFrame(errors, columns=["filename", "error"]).to_csv(error_csv, index=False)

    if not rows:
        raise ValueError(f"没有成功提取的音频，详见 {error_csv}")

    pd.DataFrame(rows).to_csv(output_csv, index=False)
    return len(rows), len(errors)


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="批量提取训练集和测试集的音频特征")
    parser.add_argument("--audio-root", type=Path, default=ROOT / "data/gun_sound_v2")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/features")
    parser.add_argument(
        "--feature-set", choices=("basic", "basic_mfcc"), default="basic_mfcc"
    )
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    config_path = args.output / "feature_config.json"
    config_path.unlink(missing_ok=True)
    with TemporaryDirectory(dir=args.output) as staging_dir:
        staging = Path(staging_dir)
        tables = {}
        for split in ("train", "test"):
            table = staging / f"{split}_{args.feature_set}.csv"
            failures = table.with_suffix(".errors.csv")
            try:
                succeeded, failed = extract_directory(
                    args.audio_root / f"gun_sound_{split}", table, args.feature_set
                )
            finally:
                if failures.is_file():
                    failures.replace(args.output / failures.name)
            tables[split] = table
            print(split, "成功", succeeded, "失败", failed)

        config = {
            "feature_set": args.feature_set,
            "extractor_sha256": feature_extractor_signature(),
            "train_sha256": _sha256(tables["train"]),
            "test_sha256": _sha256(tables["test"]),
        }
        config_file = staging / config_path.name
        config_file.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        for table in tables.values():
            table.replace(args.output / table.name)
        config_file.replace(config_path)


if __name__ == "__main__":
    main()
