"""验证正式训练在拟合前拒绝错误来源和数据划分。"""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from algorithms.audio_features import BASIC_FEATURE_COLUMNS, feature_extractor_signature
from algorithms.train import run, sha256


class TrainingInputChecks(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.train_csv = root / "train.csv"
        self.test_csv = root / "test.csv"
        self.output = root / "output"
        self.write_table(self.train_csv, 0)
        self.write_table(self.test_csv, 10)
        self.manifest = {
            "feature_set": "basic",
            "extractor_sha256": feature_extractor_signature(),
            "train_sha256": sha256(self.train_csv),
            "test_sha256": sha256(self.test_csv),
        }

    @staticmethod
    def write_table(path, offset):
        rows = [
            {"weapon": "m4", **dict.fromkeys(BASIC_FEATURE_COLUMNS, offset + index)}
            for index in range(3)
        ]
        pd.DataFrame(rows).to_csv(path, index=False)

    def test_identical_train_and_test_tables_are_rejected(self):
        self.test_csv.write_bytes(self.train_csv.read_bytes())
        with self.assertRaisesRegex(ValueError, "训练集与测试集"):
            run(self.train_csv, self.test_csv, self.output)
        self.assertFalse(self.output.exists())

    def test_modified_table_does_not_match_the_manifest(self):
        self.write_table(self.test_csv, 20)
        with self.assertRaisesRegex(ValueError, "清单"):
            run(
                self.train_csv,
                self.test_csv,
                self.output,
                source="audio_reextracted",
                extractor_config=self.manifest,
            )
        self.assertFalse(self.output.exists())

    def test_formal_tables_require_all_course_labels(self):
        with self.assertRaisesRegex(ValueError, "nogun"):
            run(
                self.train_csv,
                self.test_csv,
                self.output,
                source="audio_reextracted",
                extractor_config=self.manifest,
            )
        self.assertFalse(self.output.exists())
