"""回归距离档位、双模型预测和旧版模型兼容。"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier

from algorithms import predict
from algorithms.audio_features import feature_extractor_signature
from algorithms.distance_labels import DISTANCE_LABELS, format_distance


class DistanceChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.models = self.root / "models"
        (self.models / "distance").mkdir(parents=True)
        self.audio = self.root / "wrong_600m_filename.mp3"
        self.audio.write_bytes(b"the filename is not a model input")
        self.features = {"duration": 4.0, "rms_mean": 0.25}
        self.save_model(self.models, "m4", ["m4", "ak"])
        self.save_model(
            self.models / "distance",
            "50m",
            list(DISTANCE_LABELS),
            target="distance_label",
        )
        self.root_patch = patch.object(predict, "ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    @staticmethod
    def save_model(directory, prediction, labels, target="weapon"):
        columns = ["duration", "rms_mean"]
        model = DummyClassifier(strategy="constant", constant=prediction)
        frame = pd.DataFrame(
            [[float(row), float(row + 1)] for row in range(len(labels))],
            columns=columns,
        )
        model.fit(frame, labels)
        model_path = directory / "best_model.joblib"
        joblib.dump(model, model_path)
        metadata = {
            "model_name": "fixture",
            "feature_set": "basic",
            "feature_columns": columns,
            "target": target,
            "source": "audio_reextracted",
            "extractor_sha256": feature_extractor_signature(),
            "labels": labels,
            "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        }
        (directory / "feature_columns.json").write_text(
            json.dumps(metadata), encoding="utf-8"
        )

    def test_reports_audio_only_tier_despite_misleading_filename(self):
        with patch.object(
            predict, "extract_features", return_value=self.features
        ) as extract:
            result = predict.predict_mp3(str(self.audio))
        extract.assert_called_once_with(str(self.audio), "basic")
        self.assertEqual(result["label"], "m4")
        self.assertEqual(result["distance_label"], "50m")
        self.assertEqual(result["distance_text"], "50m 左右")

    def test_no_gun_prediction_never_claims_a_distance(self):
        self.save_model(self.models, "nogun", ["m4", "nogun"])
        with patch.object(predict, "extract_features", return_value=self.features):
            result = predict.predict_mp3(str(self.audio))
        self.assertEqual(result["label"], "nogun")
        self.assertNotIn("distance_label", result)
        self.assertNotIn("distance_text", result)

    def test_missing_optional_distance_model_keeps_weapon_prediction(self):
        (self.models / "distance" / "best_model.joblib").unlink()
        with (
            self.assertLogs("algorithms.predict", level="WARNING"),
            patch.object(predict, "extract_features", return_value=self.features),
        ):
            result = predict.predict_mp3(str(self.audio))
        self.assertEqual(result["label"], "m4")
        self.assertNotIn("distance_label", result)

    def test_standalone_legacy_weapon_model_still_loads(self):
        self.assertTrue(predict.is_prediction_available())
        self.assertTrue(predict.is_prediction_available("distance_label"))

    def test_course_tiers_are_explicitly_descriptive(self):
        self.assertEqual(DISTANCE_LABELS, ("0m", "50m", "100m", "200m", "400m", "600m"))
        self.assertEqual(format_distance("50m"), "50m 左右")
        self.assertEqual(format_distance("0m"), "近距离（0m 档）")
        with self.assertRaises(ValueError):
            format_distance("800m")


if __name__ == "__main__":
    unittest.main()
