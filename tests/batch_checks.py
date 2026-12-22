import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf

from algorithms import audio_features, batch_extract


class BatchChecks(unittest.TestCase):
    def test_signature_ignores_plotting_and_line_endings(self):
        original = Path(audio_features.__file__).read_text(encoding="utf-8")
        signature = audio_features.feature_extractor_signature()

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "audio_features.py"
            with patch.object(audio_features, "__file__", str(source)):
                plotting_changed = original.replace('"Audio waveform"', '"Waveform"')
                source.write_bytes(
                    plotting_changed.replace("\n", "\r\n").encode("utf-8")
                )
                self.assertEqual(
                    audio_features.feature_extractor_signature(), signature
                )

                source.write_bytes(
                    original.replace(
                        "frame_length = 2048", "frame_length = 1024"
                    ).encode("utf-8")
                )
                self.assertNotEqual(
                    audio_features.feature_extractor_signature(), signature
                )

    def test_manifest_binds_both_csvs_and_is_removed_before_failed_rerun(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audio = root / "recordings"
            output = root / "results"
            for split in ("train", "test"):
                split_dir = audio / f"gun_sound_{split}"
                split_dir.mkdir(parents=True)
                sample = split_dir / "m4_0m_center_0000.mp3"
                sf.write(sample, np.zeros(2205), 22050, format="MP3")

            argv = [
                "batch_extract.py",
                "--audio-root",
                str(audio),
                "--output",
                str(output),
                "--feature-set",
                "basic",
            ]
            manifest = output / "feature_config.json"
            with patch("sys.argv", argv):
                batch_extract.main()
                config = json.loads(manifest.read_text(encoding="utf-8"))
                self.assertEqual(config["feature_set"], "basic")
                self.assertEqual(
                    config["extractor_sha256"],
                    audio_features.feature_extractor_signature(),
                )
                for split in ("train", "test"):
                    csv = output / f"{split}_basic.csv"
                    self.assertEqual(
                        config[f"{split}_sha256"],
                        hashlib.sha256(csv.read_bytes()).hexdigest(),
                    )

                sample.write_bytes(b"broken mp3")
                with self.assertRaises(ValueError):
                    batch_extract.main()
                self.assertFalse(manifest.exists())
                self.assertIn(
                    sample.name,
                    (output / "test_basic.errors.csv").read_text(encoding="utf-8"),
                )

                test_csv = output / "test_basic.csv"
                with self.assertRaises(ValueError):
                    batch_extract.extract_directory(sample.parent, test_csv)
                self.assertFalse(test_csv.exists())


if __name__ == "__main__":
    unittest.main()
