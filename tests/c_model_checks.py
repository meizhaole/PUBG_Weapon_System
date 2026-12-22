"""C 的接口契约与失效分支；通过替身隔离尚未交付的 B。"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier

from algorithms import predict
from algorithms.audio_features import feature_extractor_signature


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
            "source": "audio_reextracted",
            "feature_set": "basic",
            "feature_columns": ["duration", "rms_mean"],
            "extractor_sha256": feature_extractor_signature(),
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
        model_path = self.root / "models/best_model.joblib"
        joblib.dump(self.model, model_path)
        self.meta["model_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
        self.write_metadata()

    def write_metadata(self):
        (self.root / "models/feature_columns.json").write_text(
            json.dumps(self.meta), encoding="utf-8"
        )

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
        for filename in ("best_model.joblib", "feature_columns.json"):
            with self.subTest(filename=filename):
                (self.root / "models" / filename).unlink()
                result = predict.predict_mp3(str(self.audio))
                self.assertFalse(result["ok"])
                self.assertEqual(result["error"], "C 的正式预测尚未接入。")
                self.save()
        with patch.object(
            predict, "extract_features", return_value={"duration": 1.0, "rms_mean": 2.0}
        ):
            self.assertTrue(predict.predict_mp3(str(self.audio))["ok"])

    def test_model_and_metadata_from_different_exports_are_rejected(self):
        self.model.constant = "m4"
        joblib.dump(self.model, self.root / "models/best_model.joblib")
        with patch.object(predict.joblib, "load") as load:
            result = predict.predict_mp3(str(self.audio))
        self.assertFalse(result["ok"])
        self.assertIn("摘要不一致", result["error"])
        load.assert_not_called()

    def test_legacy_model_metadata_without_digest_is_rejected(self):
        del self.meta["model_sha256"]
        self.write_metadata()
        with patch.object(predict.joblib, "load") as load:
            result = predict.predict_mp3(str(self.audio))
        self.assertFalse(result["ok"])
        self.assertIn("缺少模型摘要", result["error"])
        load.assert_not_called()

    def test_model_source_is_required(self):
        del self.meta["source"]
        self.write_metadata()
        with patch.object(predict.joblib, "load") as load:
            result = predict.predict_mp3(str(self.audio))
        self.assertFalse(result["ok"])
        load.assert_not_called()

    def test_missing_or_different_extractor_signature_is_rejected(self):
        del self.meta["extractor_sha256"]
        for signature in (None, "0" * 64):
            with self.subTest(signature=signature):
                if signature is not None:
                    self.meta["extractor_sha256"] = signature
                self.write_metadata()
                with patch.object(predict.joblib, "load") as load:
                    result = predict.predict_mp3(str(self.audio))
                self.assertFalse(result["ok"])
                load.assert_not_called()

    def test_model_load_error_does_not_expose_server_path(self):
        model_path = self.root / "models/best_model.joblib"
        with patch.object(predict.joblib, "load", side_effect=OSError(str(model_path))):
            result = predict.predict_mp3(str(self.audio))
        self.assertFalse(result["ok"])
        self.assertNotIn(str(model_path), result["error"])


if __name__ == "__main__":
    unittest.main()
