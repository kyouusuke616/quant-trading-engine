from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import unittest

from qtre.backtest import run_f1, run_f1_monthly
from qtre.data.snapshot import parse_snapshot
from qtre.reporting.f1_trail import build_decision_trace, build_order_attempts
from qtre.storage import Storage, StorageError, persist_f1_result

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
FIRST = datetime(2025, 1, 31, 20, 7, tzinfo=timezone.utc)
DECISIONS = tuple(datetime(2025, m, d, 20, 7, tzinfo=timezone.utc) for m, d in ((1, 31), (2, 28), (3, 31)))
STARTED = datetime(2026, 12, 17, tzinfo=timezone.utc)


class PersistF1Tests(unittest.TestCase):
    def setUp(self) -> None:
        payload = json.loads((EXAMPLES / "synthetic_f1_monthly_v1.json").read_text())
        self.snapshot = parse_snapshot(payload)
        self.result = run_f1_monthly(self.snapshot, decision_ats=DECISIONS)
        self.db = Storage()
        self.addCleanup(self.db.close)

    def count(self, table: str) -> int:
        return self.db.connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def test_persisting_does_not_change_the_engine_result(self) -> None:
        before = deepcopy(self.result)
        persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        self.assertEqual(self.result, before)
        rerun = run_f1_monthly(self.snapshot, decision_ats=DECISIONS)
        self.assertEqual(rerun["manifest"]["run_id"], self.result["manifest"]["run_id"])

    def test_row_counts_match_result_and_trail(self) -> None:
        run_id = persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        self.assertEqual(run_id, self.result["manifest"]["run_id"])
        self.assertEqual(self.count("orders"), len(self.result["orders"]))
        self.assertEqual(self.count("fill"), len(self.result["fills"]))
        self.assertEqual(self.count("nav"), len(self.result["nav"]))
        self.assertEqual(self.count("decision_trace"), len(build_decision_trace(self.result)))
        self.assertEqual(self.count("order_attempt"), len(build_order_attempts(self.result)))

    def test_nav_round_trips_exactly_and_incomplete_is_never_zero(self) -> None:
        run_id = persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        stored = {row["session"]: row for row in self.db.nav_series(run_id)}
        incomplete = 0
        for row in self.result["nav"]:
            saved = stored[row["session"]]
            self.assertEqual(saved["cash"], row["cash_brl"])
            if row["status"] == "NAV_INCOMPLETO":
                incomplete += 1
                self.assertIsNone(saved["nav"])
                self.assertEqual(saved["status"], "NAV_INCOMPLETO")
            else:
                self.assertEqual(saved["nav"], row["nav_brl"])
                self.assertEqual(saved["status"], "OK")
        self.assertGreaterEqual(incomplete, 0)

    def test_fills_reconcile_with_engine_amounts(self) -> None:
        run_id = persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        rows = self.db.connection.execute(
            "SELECT order_id, filled_at, price, quantity, cost, slippage FROM fill WHERE run_id = ?",
            (run_id,)).fetchall()
        saved = {(r["order_id"], r["filled_at"][:10]): r for r in rows}
        for fill in self.result["fills"]:
            row = saved[(fill["order_id"], fill["session"])]
            self.assertEqual(Decimal(row["price"]), fill["price"])
            self.assertEqual(row["quantity"], fill["quantity"])
            self.assertEqual(Decimal(row["cost"]), fill["fees"])
            self.assertEqual(Decimal(row["slippage"]), fill["spread_cost"] + fill["slippage_cost"])

    def test_sells_are_stored_as_sell(self) -> None:
        run_id = persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        sells = self.db.connection.execute(
            "SELECT COUNT(*) FROM orders WHERE run_id = ? AND side = 'SELL'", (run_id,)).fetchone()[0]
        self.assertEqual(sells, sum(1 for o in self.result["orders"] if o["side"] == "sell"))
        self.assertGreater(sells, 0)

    def test_run_row_records_provenance(self) -> None:
        run_id = persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        row = self.db.connection.execute("SELECT * FROM run WHERE run_id = ?", (run_id,)).fetchone()
        self.assertEqual(row["content_hash"], self.snapshot.content_hash)
        self.assertEqual(row["code_commit"], self.result["manifest"]["code_hash"])
        self.assertIsNone(row["seed"])
        self.assertTrue(row["seed_reason"])
        self.assertEqual(json.loads(row["config_json"])["run_id"], run_id)

    def test_second_persist_of_same_run_is_rejected_and_leaves_no_partial_rows(self) -> None:
        persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        counts = {t: self.count(t) for t in ("orders", "fill", "nav", "decision_trace", "order_attempt")}
        with self.assertRaises(StorageError):
            persist_f1_result(self.db, self.snapshot, self.result, started_at=STARTED)
        self.assertEqual(counts, {t: self.count(t) for t in counts})

    def test_failure_midway_rolls_back_everything(self) -> None:
        broken = dict(self.result)
        broken["nav"] = tuple(self.result["nav"]) + (dict(self.result["nav"][0]),)
        with self.assertRaises(StorageError):
            persist_f1_result(self.db, self.snapshot, broken, started_at=STARTED)
        for table in ("snapshot", "run", "orders", "fill", "nav", "decision_trace", "order_attempt", "bar"):
            self.assertEqual(self.count(table), 0, table)

    def test_result_from_another_snapshot_is_rejected(self) -> None:
        other = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_v1.json").read_text()))
        with self.assertRaises(StorageError):
            persist_f1_result(self.db, other, self.result, started_at=STARTED)

    def test_single_formation_run_persists(self) -> None:
        snapshot = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_v1.json").read_text()))
        result = run_f1(snapshot, decision_at=FIRST)
        run_id = persist_f1_result(self.db, snapshot, result, started_at=STARTED)
        self.assertEqual(self.count("fill"), len(result["fills"]))
        self.assertEqual(len(self.db.nav_series(run_id)), len(result["nav"]))

    def test_cash_control_without_orders_persists(self) -> None:
        snapshot = parse_snapshot(json.loads((EXAMPLES / "synthetic_f1_v1.json").read_text()))
        result = run_f1(snapshot, decision_at=FIRST, control_id="cash")
        persist_f1_result(self.db, snapshot, result, started_at=STARTED)
        self.assertEqual(self.count("orders"), 0)
        self.assertEqual(self.count("nav"), len(result["nav"]))


if __name__ == "__main__":
    unittest.main()
