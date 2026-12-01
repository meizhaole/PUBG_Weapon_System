"""验证协作骨架可以独立导入并遵守模拟结果约定。"""

from unittest.mock import patch

import matplotlib.pyplot as plt
import numpy as np
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from audio_features import BASIC_FEATURE_COLUMNS, extract_features, plot_audio
from predict import mock_prediction, predict_mp3
from weapon_manager import WeaponManager


class InterfaceTests(unittest.TestCase):
    def test_mock_returns_explicit_result(self):
        self.assertEqual(
            mock_prediction(),
            {
                "ok": True,
                "label": "m4",
                "confidence": None,
                "model_name": "mock",
                "error": None,
            },
        )

    def test_formal_prediction_reports_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            result = predict_mp3(str(Path(directory) / "missing.mp3"))
        self.assertFalse(result["ok"])
        self.assertIsNone(result["label"])
        self.assertIn("找不到", result["error"])

    def test_formal_prediction_does_not_use_mock(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.mp3"
            path.write_bytes(b"placeholder")
            result = predict_mp3(str(path))
        self.assertFalse(result["ok"])
        self.assertIsNone(result["model_name"])
        self.assertIn("尚未接入", result["error"])

    def test_audio_interfaces_return_figures_and_basic_features(self):
        sample_rate = 8000
        time_axis = np.arange(4096) / sample_rate
        samples = np.sin(2 * np.pi * 1000 * time_axis)

        with patch("audio_features._load_audio", return_value=(samples, sample_rate)):
            waveform, spectrum = plot_audio("sample.mp3")
            self.addCleanup(plt.close, waveform)
            self.addCleanup(plt.close, spectrum)
            features = extract_features("sample.mp3")

        self.assertEqual(waveform.axes[0].get_xlabel(), "Time (s)")
        self.assertEqual(spectrum.axes[0].get_xlabel(), "Frequency (Hz)")
        self.assertEqual(tuple(features), BASIC_FEATURE_COLUMNS)
        self.assertTrue(np.isfinite(list(features.values())).all())

    def test_label_mapping_reads_workbook_and_handles_unknown_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            (root / "config").mkdir()
            mapping = Path(__file__).resolve().parents[1] / "config" / "label_map.json"
            (root / "config" / "label_map.json").write_bytes(mapping.read_bytes())
            workbook = Workbook()
            workbook.active.append(("Number", "Name", "Damage"))
            workbook.active.append((6, "98K", 40))
            workbook.active.append((2, "M416", 40))
            workbook.save(root / "data" / "Arms.xlsx")
            workbook.close()

            manager = WeaponManager(root)
            weapon = manager.get_weapon_by_label("m4")
            self.assertIsNotNone(weapon)
            self.assertEqual(weapon.weapon_id, 2)
            self.assertEqual(weapon.weapon_name, "M416")
            self.assertIs(manager.get_weapon(2), weapon)
            kar = manager.get_weapon_by_label("kar")
            self.assertIsNotNone(kar)
            self.assertEqual(kar.weapon_id, 6)
            self.assertEqual(kar.weapon_name, "98K")
            self.assertIs(manager.get_weapon(6), kar)
            self.assertIsNone(manager.get_weapon_by_label("nogun"))
            self.assertIsNone(manager.get_weapon_by_label("dbs"))


if __name__ == "__main__":
    unittest.main()
