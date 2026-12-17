"""E4 receipt and independent verifier: valid case, one-byte counterproofs, CLI under python -I."""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from qtre.reporting.decision_trail import AssetDecision, DecisionTrail
from qtre.reporting.receipt import (ReceiptError, build_receipt, verify_receipt, write_receipt)
from qtre.validation.selection import AttemptRegistry

import test_f2_audit

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
CODE = {"git_commit": "0" * 40, "dirty": False, "python": "3", "platform": "test"}


def make_case(base: Path, **overrides):
    run = test_f2_audit.AuditTests().build_four_cycles(base / "run")
    registry = AttemptRegistry()
    registry.register(strategy_id="momentum_12_2", params={}, sharpe_per_period=0.1, n_obs=4)
    registry.save(base / "attempts.jsonl")
    trail = DecisionTrail("run", {"k": "v"})
    trail.record("2025-01-31T20:07:00+00:00", [AssetDecision(
        asset="A", eligible=True, reason="ok", score="1", target_weight="0.1",
        input_available_at="2025-01-31T19:00:00+00:00", orders=())])
    (base / "trail.jsonl").write_text(trail.to_jsonl())
    (base / "protocolo.md").write_text("protocolo v1\n")
    kwargs = dict(base_dir=base, registry_path=base / "attempts.jsonl",
                  trail_path=base / "trail.jsonl", preregistration=[base / "protocolo.md"],
                  cuts={"dev_end": "2025-02-28", "final_start": "2025-03-01"},
                  seeds={"engine": {"seed": None, "reason": "deterministic"}}, code=CODE, now=NOW)
    kwargs.update(overrides)
    receipt = build_receipt(run, **kwargs)
    write_receipt(receipt, base / "receipt.json")
    return run, receipt


class ReceiptTests(unittest.TestCase):
    def test_valid_receipt_verifies_and_every_check_passes(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            _, receipt = make_case(base)
            report = verify_receipt(base / "receipt.json")
            self.assertEqual(report["status"], "VALID", report)
            self.assertEqual({c["name"] for c in report["checks"]},
                             {"manifest", "replay", "audit_reexecution", "attempt_registry",
                              "decision_trail", "preregistration", "randomness"})
            self.assertIsNone(receipt["time_anchor"])
            self.assertTrue(any("not proof of date" in w for w in report["warnings"]))

    def test_one_byte_change_in_any_referenced_file_fails(self):
        for name in ("run/orders.jsonl", "run/manifest.json", "run/audit.json", "run/snapshot.json",
                     "attempts.jsonl", "trail.jsonl", "protocolo.md"):
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                base = Path(tmp)
                make_case(base)
                target = base / name
                data = bytearray(target.read_bytes())
                data[len(data) // 2] ^= 0x01
                target.write_bytes(bytes(data))
                self.assertNotEqual(verify_receipt(base / "receipt.json")["status"], "VALID")

    def test_edited_cuts_or_receipt_fields_fail(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            make_case(base)
            receipt = json.loads((base / "receipt.json").read_text())
            receipt["preregistration"]["cuts"]["final_start"] = "2025-01-01"
            (base / "receipt.json").write_text(json.dumps(receipt))
            report = verify_receipt(base / "receipt.json")
            self.assertEqual(report["status"], "INVALID")
            self.assertIn("preregistration", [c["name"] for c in report["checks"] if not c["ok"]])

    def test_dirty_tree_is_reported_not_hidden(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            make_case(base, code={**CODE, "dirty": True})
            report = verify_receipt(base / "receipt.json")
            self.assertEqual(report["status"], "VALID")
            self.assertTrue(any("dirty" in w for w in report["warnings"]))

    def test_null_seed_requires_a_reason_and_garbage_is_unreadable(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self.assertRaises(ReceiptError):
                make_case(base, seeds={"bootstrap": {"seed": None}})
        with TemporaryDirectory() as tmp:
            bad = Path(tmp) / "receipt.json"
            bad.write_text("not json")
            self.assertEqual(verify_receipt(bad)["status"], "UNREADABLE")

    def test_cli_runs_isolated_with_exit_codes(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            make_case(base)
            cmd = [sys.executable, "-I", str(ROOT / "tools" / "qtre_verify.py"), str(base / "receipt.json")]
            ok = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("RESULT: VALID", ok.stdout)
            (base / "protocolo.md").write_text("changed\n")
            bad = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(bad.returncode, 1)
            self.assertIn("[FAIL] preregistration", bad.stdout)
            (base / "receipt.json").write_text("nope")
            self.assertEqual(subprocess.run(cmd, capture_output=True, text=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
