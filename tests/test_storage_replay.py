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
        with self.assertRaisesRegex(StorageError, "ranking"):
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

    def test_pre_open_fill_time_is_detected(self) -> None:
        self.tamper("UPDATE fill SET filled_at = substr(filled_at, 1, 11) || '00:00:00.000000Z' WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "no order-attempt transition at the fill time"):
            verify_run(self.db, self.run_id)

    def test_consistently_moved_pre_open_fill_is_detected(self) -> None:
        early = "substr(filled_at, 1, 11) || '00:00:00.000000Z'"
        row = self.db.connection.execute("SELECT order_id, filled_at FROM fill WHERE rowid = 1").fetchone()
        self.tamper(f"UPDATE order_attempt SET at = substr(at, 1, 11) || '00:00:00.000000Z' "
                    f"WHERE order_id = ? AND at = ?", row["order_id"], row["filled_at"])
        self.db.connection.execute(f"UPDATE fill SET filled_at = {early} WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "precedes the observed open"):
            verify_run(self.db, self.run_id)

    def test_execution_input_published_after_the_fill_is_detected(self) -> None:
        self.tamper("UPDATE open_quote SET available_at = '2099-01-01T00:00:00.000000Z' WHERE rowid = (SELECT MIN(rowid) FROM open_quote WHERE instrument_id = (SELECT instrument_id FROM fill_detail WHERE rowid = 1) AND session = (SELECT session FROM fill_detail WHERE rowid = 1))")
        with self.assertRaisesRegex(StorageError, "not available at the fill time"):
            verify_run(self.db, self.run_id)

    def test_selection_flip_is_detected(self) -> None:
        self.tamper("UPDATE decision_trace SET selected = 0, outcome = 'NOT_SELECTED', order_id = NULL, target_weight = NULL WHERE rowid = (SELECT MIN(rowid) FROM decision_trace WHERE selected = 1)")
        with self.assertRaisesRegex(StorageError, "selection differs"):
            verify_run(self.db, self.run_id)

    def test_portfolio_reason_tampering_is_detected(self) -> None:
        self.tamper("UPDATE decision_trace SET portfolio_reason = 'fewer_than_five_eligible' WHERE rowid = (SELECT MIN(rowid) FROM decision_trace)")
        with self.assertRaisesRegex(StorageError, "portfolio_reason"):
            verify_run(self.db, self.run_id)

    def test_dropping_the_order_link_is_detected(self) -> None:
        self.tamper("UPDATE decision_trace SET outcome = 'ZERO_QUANTITY', order_id = NULL, target_weight = NULL WHERE rowid = (SELECT MIN(rowid) FROM decision_trace WHERE order_id IS NOT NULL)")
        with self.assertRaisesRegex(StorageError, "disagree on order ids"):
            verify_run(self.db, self.run_id)

    def test_target_weight_tampering_is_detected(self) -> None:
        self.tamper("UPDATE decision_trace SET target_weight = NULL WHERE order_id IS NOT NULL AND rowid = (SELECT MIN(rowid) FROM decision_trace WHERE order_id IS NOT NULL)")
        with self.assertRaisesRegex(StorageError, "target_weight"):
            verify_run(self.db, self.run_id)

    def test_fill_price_differs_from_independent_recomputation(self) -> None:
        self.tamper("UPDATE fill SET price = '1.0000' WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "independent recomputation"):
            verify_run(self.db, self.run_id)

    def test_reference_price_must_be_the_stored_open(self) -> None:
        self.tamper("UPDATE fill_detail SET reference_price = '1' WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "stored tradable open"):
            verify_run(self.db, self.run_id)

    def test_mark_must_match_the_stored_bar_close(self) -> None:
        self.tamper("UPDATE nav_mark SET price = '1' WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "differs from ledger or bar"):
            verify_run(self.db, self.run_id)

    def test_missing_mark_for_a_held_position_is_detected(self) -> None:
        self.tamper("DELETE FROM nav_mark WHERE rowid = (SELECT MIN(rowid) FROM nav_mark)")
        with self.assertRaisesRegex(StorageError, "do not cover the ledger positions"):
            verify_run(self.db, self.run_id)

    def test_order_input_keys_are_stored_and_compared(self) -> None:
        count = self.db.connection.execute("SELECT COUNT(*) FROM order_input").fetchone()[0]
        self.assertEqual(count, len(self.result["orders"]))
        self.tamper("UPDATE order_input SET input_keys = '[]' WHERE rowid = 1")
        with self.assertRaisesRegex(StorageError, "order_attempts differ"):
            compare_with_result(self.db, self.result)

    def test_single_formation_and_cash_control_verify(self) -> None:
        snapshot = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_v1.json").read_text()))
        for control in (None, "cash", "equal_weight"):
            db = Storage()
            self.addCleanup(db.close)
            result = run_f1(snapshot, decision_at=DECISIONS[0], control_id=control)
            run_id = persist_f1_result(db, snapshot, result, started_at=STARTED)
            verify_run(db, run_id)
            compare_with_result(db, result)


class TraceRuleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_v1.json").read_text()))
        self.db = Storage()
        self.addCleanup(self.db.close)
        self.db.insert_snapshot(self.snapshot)
        self.db.insert_run(run_id="M", content_hash=self.snapshot.content_hash,
                           config={"config": {"initial_cash": "100000"}}, code_commit="c",
                           environment="e", started_at=STARTED, seed_reason="deterministic")

    def add(self, decision: datetime, count: int, *, portfolio_reason: str, selected: set[int],
            ineligible: int = 0) -> None:
        for i in range(1, count + 1):
            chosen = i in selected
            self.db.insert_decision_trace(
                run_id="M", decision_at=decision, instrument_id=f"E{i:02d}", eligible=True, reason="ok",
                selected=chosen, portfolio_reason=portfolio_reason,
                outcome=("ZERO_QUANTITY" if chosen else
                         "NOT_SELECTED" if portfolio_reason == "targets_formed" else "PORTFOLIO_NOT_FORMED"),
                input_keys=[], score=str(100 - i), rank=i)
        for j in range(ineligible):
            self.db.insert_decision_trace(
                run_id="M", decision_at=decision, instrument_id=f"X{j:02d}", eligible=False,
                reason="low_price", selected=False, portfolio_reason=portfolio_reason,
                outcome="INELIGIBLE", input_keys=[])

    def test_top_ten_cut_and_ineligible_rows_verify(self) -> None:
        self.add(DECISIONS[0], 12, portfolio_reason="targets_formed", selected=set(range(1, 11)), ineligible=2)
        verify_run(self.db, "M")

    def test_fewer_than_five_eligible_selects_nobody(self) -> None:
        self.add(DECISIONS[0], 4, portfolio_reason="fewer_than_five_eligible", selected=set(), ineligible=1)
        verify_run(self.db, "M")

    def test_eleventh_name_selected_is_rejected(self) -> None:
        self.add(DECISIONS[0], 12, portfolio_reason="targets_formed", selected=set(range(1, 12)))
        with self.assertRaisesRegex(StorageError, "top-10"):
            verify_run(self.db, "M")

    def test_formed_portfolio_with_four_eligible_is_rejected(self) -> None:
        self.add(DECISIONS[0], 4, portfolio_reason="targets_formed", selected={1, 2, 3, 4})
        with self.assertRaisesRegex(StorageError, "portfolio_reason"):
            verify_run(self.db, "M")

    def test_ranking_must_follow_the_score(self) -> None:
        self.add(DECISIONS[0], 6, portfolio_reason="targets_formed", selected=set(range(1, 7)))
        self.db.connection.execute("DROP TRIGGER decision_trace_no_update")
        self.db.connection.execute("UPDATE decision_trace SET score = '1' WHERE instrument_id = 'E01'")
        with self.assertRaisesRegex(StorageError, "ranking"):
            verify_run(self.db, "M")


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
