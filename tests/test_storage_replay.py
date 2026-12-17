from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from qtre.backtest import run_f1, run_f1_monthly
from qtre.data.snapshot import parse_snapshot
from qtre.storage import Storage, StorageError, compare_with_result, persist_f1_result, verify_run
from qtre.storage.schema import TABLES

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
DECISIONS = tuple(datetime(2025, m, d, 20, 7, tzinfo=timezone.utc) for m, d in ((1, 31), (2, 28), (3, 31)))
STARTED = datetime(2026, 12, 17, tzinfo=timezone.utc)


class ReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_monthly_v1.json").read_text()))
        self.result = run_f1_monthly(self.snapshot, decision_ats=DECISIONS)
        self.db = Storage()
        self.addCleanup(self.db.close)
        self.run_id = persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)

    def tamper(self, sql: str, *params) -> None:
        for table in TABLES:
            for action in ("update", "delete"):
                self.db.connection.execute(f"DROP TRIGGER IF EXISTS {table}_no_{action}")
        cursor = self.db.connection.execute(sql, params)
        self.assertGreater(cursor.rowcount, 0)

    def test_untouched_run_verifies_and_matches_result(self) -> None:
        verify_run(self.db, self.run_id)
        compare_with_result(self.db, self.result)

    def test_unknown_run_is_rejected(self) -> None:
        with self.assertRaises(StorageError):
            verify_run(self.db, "missing")

    def test_cost_decomposition_tampering_is_detected(self) -> None:
        self.tamper("UPDATE fill_detail SET fees = '999.99' WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "cost decomposition"):
            verify_run(self.db, self.run_id)

    def test_ledger_cash_tampering_is_detected(self) -> None:
        self.tamper("UPDATE ledger_event SET cash_brl = '1.00' WHERE seq = 2")
        with self.assertRaisesRegex(StorageError, "ledger"):
            verify_run(self.db, self.run_id)

    def test_nav_tampering_is_detected(self) -> None:
        self.tamper("UPDATE nav SET nav = '1.00' WHERE status = 'OK' AND rowid = (SELECT MIN(rowid) FROM nav WHERE status = 'OK')")
        with self.assertRaisesRegex(StorageError, "NAV is not cash"):
            verify_run(self.db, self.run_id)

    def test_mark_tampering_is_detected(self) -> None:
        self.tamper("UPDATE nav_mark SET price = '1' WHERE rowid = 1")
        with self.assertRaises(StorageError):
            verify_run(self.db, self.run_id)

    def test_fill_quantity_tampering_is_detected(self) -> None:
        self.tamper("UPDATE fill SET quantity = quantity + 1 WHERE rowid = 1")
        with self.assertRaises(StorageError):
            verify_run(self.db, self.run_id)

    def test_rank_tampering_is_detected(self) -> None:
        self.tamper("UPDATE decision_trace SET rank = 99 WHERE rank = 1 AND rowid = (SELECT MIN(rowid) FROM decision_trace WHERE rank = 1)")
        with self.assertRaisesRegex(StorageError, "ranks"):
            verify_run(self.db, self.run_id)

    def test_trace_tampering_is_caught_by_the_result_comparison(self) -> None:
        self.tamper("UPDATE decision_trace SET reason = 'low_price' WHERE reason = 'ok' AND rowid = (SELECT MIN(rowid) FROM decision_trace WHERE reason = 'ok')")
        with self.assertRaisesRegex(StorageError, "decision_trace differs"):
            compare_with_result(self.db, self.result)

    def test_attempt_tampering_is_caught_by_the_result_comparison(self) -> None:
        self.tamper("UPDATE order_attempt SET reason = 'x' WHERE seq = 0 AND rowid = 1")
        with self.assertRaisesRegex(StorageError, "order_attempts differ"):
            compare_with_result(self.db, self.result)

    def test_incomplete_nav_must_declare_missing_marks(self) -> None:
        row = self.db.connection.execute("SELECT session FROM nav WHERE status = 'NAV_INCOMPLETO' LIMIT 1").fetchone()
        if row is None:
            self.skipTest("fixture has no incomplete NAV")
        self.tamper("UPDATE nav_detail SET missing_marks = '[]' WHERE session = ?", row["session"])
        with self.assertRaisesRegex(StorageError, "incomplete NAV"):
            verify_run(self.db, self.run_id)

    def test_single_formation_and_cash_control_verify(self) -> None:
        snapshot = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_v1.json").read_text()))
        for control in (None, "cash", "equal_weight"):
            db = Storage()
            self.addCleanup(db.close)
            result = run_f1(snapshot, decision_at=DECISIONS[0], control_id=control)
            run_id = persist_f1_result(db, snapshot, result, started_at=STARTED)
            verify_run(db, run_id)
            compare_with_result(db, result)


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        env = {"PYTHONPATH": f"{ROOT / 'src'}", "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run([sys.executable, "-m", "qtre.storage.cli", *args],
                              capture_output=True, text=True, env=env, cwd=ROOT)

    def test_monthly_run_is_persisted_and_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "runs.db"
            done = self.run_cli("--snapshot", str(EXAMPLES / "synthetic_f1_monthly_v1.json"),
                                "--db", str(db), *sum((["--decision", d.isoformat()] for d in DECISIONS), []),
                                "--started-at", "2026-12-17T00:00:00+00:00")
            self.assertEqual(done.returncode, 0, done.stderr)
            storage = Storage(str(db))
            try:
                verify_run(storage, done.stdout.strip())
            finally:
                storage.close()
            again = self.run_cli("--snapshot", str(EXAMPLES / "synthetic_f1_monthly_v1.json"),
                                 "--db", str(db), *sum((["--decision", d.isoformat()] for d in DECISIONS), []))
            self.assertEqual(again.returncode, 1)
            self.assertIn("error:", again.stderr)

    def test_control_requires_a_single_decision(self) -> None:
        done = self.run_cli("--snapshot", str(EXAMPLES / "synthetic_f1_v1.json"), "--db", ":memory:",
                            "--decision", DECISIONS[0].isoformat(), "--decision", DECISIONS[1].isoformat(),
                            "--control", "cash")
        self.assertNotEqual(done.returncode, 0)


if __name__ == "__main__":
    unittest.main()
