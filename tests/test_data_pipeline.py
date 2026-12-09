from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qtre.data.pipeline import DataValidationError, build_dataset, validate_bars_csv, verify_dataset

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SOURCE = EXAMPLES / "synthetic_normal_v1.json"
STAMP = "2026-12-09T12:00:00Z"


class DataPipelineTests(unittest.TestCase):
    def build(self, tmp: str) -> Path:
        out = Path(tmp) / "data"
        build_dataset(SOURCE, out, collected_at=STAMP)
        return out

    def test_records_collection_date_and_manual_rows(self) -> None:
        with TemporaryDirectory() as tmp:
            out = self.build(tmp)
            manifest = verify_dataset(out)
            self.assertEqual(manifest["collected_at"], STAMP)
            self.assertEqual(manifest["outputs"]["bars.csv"]["rows"], 6)
            lines = (out / "bars.csv").read_text().splitlines()
            self.assertTrue(lines[1].startswith("SYN-001,2025-01-30,10,10.4,9.8,10.2,10000,102000"))

    def test_deterministic_given_collection_date(self) -> None:
        with TemporaryDirectory() as a, TemporaryDirectory() as b:
            self.assertEqual((self.build(a) / "manifest.json").read_bytes(), (self.build(b) / "manifest.json").read_bytes())

    def test_rejects_duplicate_unordered_nan_and_tamper(self) -> None:
        with TemporaryDirectory() as tmp:
            csv_path = self.build(tmp) / "bars.csv"
            lines = csv_path.read_text().splitlines()
            cases = {
                "duplicate": [lines[0], lines[1], lines[1]],
                "unordered": [lines[0], lines[2], lines[1]],
                "nan": [lines[0], lines[1].replace("10.2", "nan")],
                "empty": [lines[0], lines[1].replace("10.2", "")],
            }
            for name, content in cases.items():
                with self.subTest(name):
                    csv_path.write_text("\n".join(content) + "\n")
                    with self.assertRaises(DataValidationError):
                        validate_bars_csv(csv_path)
            csv_path.write_text("\n".join(lines) + "\n")
            validate_bars_csv(csv_path)
            csv_path.write_text("\n".join(lines).replace("10.2", "10.3", 1) + "\n")
            with self.assertRaisesRegex(DataValidationError, "hash mismatch"):
                verify_dataset(csv_path.parent)

    def test_collected_at_requires_offset(self) -> None:
        with TemporaryDirectory() as tmp:
            with self.assertRaises(DataValidationError):
                build_dataset(SOURCE, Path(tmp), collected_at="2026-12-09T12:00:00")


if __name__ == "__main__":
    unittest.main()
