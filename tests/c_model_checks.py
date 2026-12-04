"""C 的接口契约与失效分支；通过替身隔离尚未交付的 B。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier

import predict


class ModelChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "models").mkdir()
        self.audio = self.root / "sample.mp3"
        self.audio.write_bytes(b"placeholder; feature extraction is mocked")
        self.meta = {
            "model_name": "fixture",
            "feature_set": "basic",
            "feature_columns": ["duration", "rms_mean"],
        }
        self.model = DummyClassifier(strategy="constant", constant="nogun")
        self.model.fit(
            pd.DataFrame(
                [[1.0, 2.0], [2.0, 3.0]], columns=self.meta["feature_columns"]
            ),
            ["m4", "nogun"],
        )
        self.save()
        self.root_patch = patch.object(predict, "ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def save(self):
        (self.root / "models/feature_columns.json").write_text(
            json.dumps(self.meta), encoding="utf-8"
        )
        joblib.dump(self.model, self.root / "models/best_model.joblib")

    def test_original_label_and_predicted_class_probability(self):
        # 字典顺序与元数据相反；Dummy constant 的预测类概率未必是最大概率。
        with patch.object(
            predict, "extract_features", return_value={"rms_mean": 2.0, "duration": 1.0}
        ) as extract:
            result = predict.predict_mp3(str(self.audio))
        extract.assert_called_once_with(str(self.audio), "basic")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["label"], "nogun")
        self.assertEqual(result["confidence"], 1.0)
        self.assertEqual(
            set(result), {"ok", "label", "confidence", "model_name", "error"}
        )

    def test_missing_and_nonfinite_features(self):
        for features in ({"duration": 1.0}, {"duration": 1.0, "rms_mean": np.nan}):
            with (
                self.subTest(features=features),
                patch.object(predict, "extract_features", return_value=features),
            ):
                result = predict.predict_mp3(str(self.audio))
                self.assertFalse(result["ok"])
                self.assertIsNone(result["label"])
                self.assertIsNone(result["model_name"])

    def test_pending_b_and_corrupt_metadata(self):
        with patch.object(predict, "extract_features", side_effect=NotImplementedError):
            self.assertIn("B", predict.predict_mp3(str(self.audio))["error"])
        self.meta["feature_columns"] = ["duration", "duration"]
        self.save()
        self.assertFalse(predict.predict_mp3(str(self.audio))["ok"])

    def test_stale_metadata_and_baseline_rejected(self):
        self.meta["feature_columns"].reverse()
        self.save()
        self.assertIn("顺序", predict.predict_mp3(str(self.audio))["error"])
        self.meta["feature_columns"].reverse()
        self.meta["source"] = "course_csv"
        self.save()
        self.assertIn("基线", predict.predict_mp3(str(self.audio))["error"])

    def test_model_missing_and_replaced_without_restart(self):
        (self.root / "models/best_model.joblib").unlink()
        self.assertFalse(predict.predict_mp3(str(self.audio))["ok"])
        self.save()
        with patch.object(
            predict, "extract_features", return_value={"duration": 1.0, "rms_mean": 2.0}
        ):
            self.assertTrue(predict.predict_mp3(str(self.audio))["ok"])


if __name__ == "__main__":
    unittest.main()
