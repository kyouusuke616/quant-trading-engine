"""Leakage benchmark: detection per class, stability and a weakened-auditor counterproof."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qtre.validation import audit_f1_run
from qtre.validation.leakage_bench import CATALOG, KNOWN_GAPS, run_leakage_bench
from qtre.reporting import _json

import test_f2_audit


class LeakageBenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.base = test_f2_audit.AuditTests().build_four_cycles(Path(cls.tmp.name) / "valid")
        cls.report = run_leakage_bench(cls.base)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_each_detectable_class_is_fully_detected(self):
        for ident in ("M1", "M2", "M3", "M4", "M5", "M7"):
            row = self.report["classes"][ident]
            self.assertGreater(row["mutants"], 0, ident)
            self.assertEqual(row["wrong"], 0, ident)

    def test_neutral_mutations_raise_no_false_positive(self):
        self.assertEqual(self.report["false_positives"], 0)
        for ident in ("N1", "N2"):
            self.assertEqual(self.report["classes"][ident]["wrong"], 0, ident)

    def test_m6_target_weight_tampering_is_now_detected(self):
        row = self.report["classes"]["M6"]
        self.assertGreater(row["mutants"], 0)
        self.assertEqual(row["wrong"], 0)
        self.assertEqual(KNOWN_GAPS, [])
        self.assertEqual(self.report["gaps"], [])
        self.assertEqual(self.report["status"], "PASS")
        self.assertEqual(self.report["not_implemented"], ["M8", "M9"])

    def test_target_weight_findings_name_the_cause(self):
        with TemporaryDirectory() as tmp:
            root = test_f2_audit.AuditTests().build_four_cycles(Path(tmp) / "run")
            orders = [json.loads(x) for x in (root / "orders.jsonl").read_text().splitlines()]
            orders[0]["target_weight"] = "0.99"
            (root / "orders.jsonl").write_bytes(b"".join(_json(o) + b"\n" for o in orders))
            from hashlib import sha256
            manifest = json.loads((root / "manifest.json").read_text())
            manifest["files"]["orders.jsonl"] = sha256((root / "orders.jsonl").read_bytes()).hexdigest()
            (root / "manifest.json").write_bytes(_json(manifest) + b"\n")
            report = audit_f1_run(root)
            self.assertEqual(report["status"], "INVALID")
            self.assertIn("target weight", report["findings"][0])

    def test_report_is_stable_in_bytes_and_catalog_is_complete(self):
        again = run_leakage_bench(self.base)
        self.assertEqual(_json(self.report), _json(again))
        self.assertEqual(set(self.report["classes"]), set(CATALOG))
        self.assertIsNone(self.report["seed"])

    def test_original_directory_is_not_modified(self):
        names = sorted(p.name for p in self.base.iterdir())
        self.assertNotIn("audit.json", names)

    def test_weakened_auditor_makes_the_bench_fail(self):
        def weak(directory):
            report = audit_f1_run(directory)
            if any("available after use" in f for f in report["findings"]):
                return {"status": "VALID", "findings": []}
            return report

        weakened = run_leakage_bench(self.base, auditor=weak)
        self.assertGreater(weakened["classes"]["M1"]["wrong"], 0)
        self.assertGreater(weakened["missed"], 0)


if __name__ == "__main__":
    unittest.main()
