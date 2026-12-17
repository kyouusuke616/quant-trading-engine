from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import sqlite3
import unittest

from qtre.data.snapshot import load_snapshot
from qtre.storage import Storage, StorageError

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
T0 = datetime(2025, 2, 3, 12, 0, tzinfo=timezone.utc)


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = load_snapshot(EXAMPLES / "synthetic_normal_v1.json")
        self.db = Storage()
        self.db.insert_snapshot(self.snapshot)
        self.db.insert_run(run_id="R1", content_hash=self.snapshot.content_hash,
                           config={"a": 1}, code_commit="abc", environment="test",
                           started_at=T0, seed=None, seed_reason="deterministic")
        self.db.insert_order(run_id="R1", order_id="O-1", instrument_id="SYN-001",
                             decision_at=T0, side="BUY", quantity=100)
        self.addCleanup(self.db.close)

    def test_decimal_round_trip_is_exact(self) -> None:
        self.db.insert_nav(run_id="R1", session="2025-02-03", status="OK",
                           cash="0.1000000000000000000001", nav="-12345678901234567890.123456789")
        row = self.db.nav_series("R1")[0]
        self.assertEqual(row["cash"], Decimal("0.1000000000000000000001"))
        self.assertEqual(row["nav"], Decimal("-12345678901234567890.123456789"))

    def test_bars_round_trip_matches_snapshot(self) -> None:
        end = self.snapshot.as_of
        stored = self.db.bars_available(self.snapshot.content_hash, end)
        self.assertEqual(len(stored), len(self.snapshot.payload["bars"]))
        original = {(r["instrument_id"], r["session"]): r for r in self.snapshot.payload["bars"]}
        for row in stored:
            source = original[(row["instrument_id"], row["session"])]
            self.assertEqual(Decimal(row["close"]), Decimal(str(source["close"])))

    def test_future_bars_are_not_visible(self) -> None:
        first = min(self.snapshot.payload["bars"], key=lambda r: r["available_at"])
        cutoff = datetime.fromisoformat(first["available_at"].replace("Z", "+00:00"))
        before = self.db.bars_available(self.snapshot.content_hash, cutoff - timedelta(seconds=1))
        at = self.db.bars_available(self.snapshot.content_hash, cutoff)
        self.assertEqual(before, [])
        self.assertTrue(all(
            datetime.strptime(r["available_at"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc) <= cutoff
            for r in at))
        self.assertGreaterEqual(len(at), 1)

    def test_naive_timestamp_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self.db.bars_available(self.snapshot.content_hash, datetime(2025, 2, 3))

    def test_append_only_blocks_update_and_delete(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.connection.execute("UPDATE orders SET quantity = 1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.connection.execute("DELETE FROM bar")

    def test_duplicate_snapshot_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self.db.insert_snapshot(self.snapshot)

    def test_seed_requires_reason(self) -> None:
        with self.assertRaises(StorageError):
            self.db.insert_run(run_id="R2", content_hash=self.snapshot.content_hash, config={},
                               code_commit="abc", environment="test", started_at=T0)

    def test_fill_must_follow_decision(self) -> None:
        with self.assertRaises(StorageError):
            self.db.insert_fill(run_id="R1", order_id="O-1", filled_at=T0,
                                price="10", quantity=100, cost="1", slippage="0")
        self.db.insert_fill(run_id="R1", order_id="O-1", filled_at=T0 + timedelta(days=1),
                            price="10", quantity=100, cost="1", slippage="-0.01")

    def test_attempt_ordering_and_balance(self) -> None:
        self.db.insert_order_attempt(run_id="R1", order_id="O-1", seq=0, at=T0, status="PENDING",
                                     reason="awaiting_open", quantity=100, filled=0, remaining=100)
        with self.assertRaises(StorageError):
            self.db.insert_order_attempt(run_id="R1", order_id="O-1", seq=1, at=T0, status="FILLED",
                                         reason="complete", quantity=100, filled=100, remaining=0)
        with self.assertRaises(StorageError):
            self.db.insert_order_attempt(run_id="R1", order_id="O-1", seq=1, at=T0 + timedelta(days=1),
                                         status="FILLED", reason="complete",
                                         quantity=100, filled=60, remaining=0)

    def test_incomplete_nav_never_zero(self) -> None:
        self.db.insert_nav(run_id="R1", session="2025-02-03", status="NAV_INCOMPLETO")
        self.assertIsNone(self.db.nav_series("R1")[0]["nav"])
        with self.assertRaises(StorageError):
            self.db.insert_nav(run_id="R1", session="2025-02-04", status="NAV_INCOMPLETO", nav="0")
        with self.assertRaises(StorageError):
            self.db.insert_nav(run_id="R1", session="2025-02-05", status="OK")

    def test_experiment_log_kind_and_non_finite(self) -> None:
        self.db.log_experiment(kind="HIPOTESE", payload={"h": "x"}, registered_at=T0, run_id="R1")
        with self.assertRaises(StorageError):
            self.db.log_experiment(kind="OUTRO", payload={}, registered_at=T0)
        with self.assertRaises(StorageError):
            self.db.insert_nav(run_id="R1", session="2025-02-06", status="OK", cash="NaN", nav="1")

    def test_file_database_reopens_without_reinitialising(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "q.db")
            first = Storage(path)
            first.insert_snapshot(self.snapshot)
            first.close()
            second = Storage(path)
            count = second.connection.execute("SELECT COUNT(*) FROM bar").fetchone()[0]
            second.close()
        self.assertEqual(count, len(self.snapshot.payload["bars"]))


if __name__ == "__main__":
    unittest.main()


class StoragePhaseTwoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = load_snapshot(EXAMPLES / "synthetic_adverse_v1.json")
        self.db = Storage()
        self.addCleanup(self.db.close)
        self.db.insert_snapshot(self.snapshot)
        self.db.insert_run(run_id="R1", content_hash=self.snapshot.content_hash, config={},
                           code_commit="abc", environment="test", started_at=T0,
                           seed_reason="deterministic")
        self.db.insert_order(run_id="R1", order_id="O-SYN-001", instrument_id="SYN-001",
                             decision_at=T0, side="BUY", quantity=10)

    def test_every_collection_round_trips_with_full_horizon(self) -> None:
        for collection in ("bars", "opens", "actions", "memberships", "symbols"):
            stored = self.db.available(collection, self.snapshot.content_hash, self.snapshot.as_of)
            self.assertEqual(len(stored), len(self.snapshot.payload[collection]), collection)

    def test_future_records_hidden_for_every_collection(self) -> None:
        for collection in ("bars", "opens", "actions", "memberships", "symbols"):
            rows = self.snapshot.payload[collection]
            if not rows:
                continue
            earliest = min(datetime.fromisoformat(r["available_at"].replace("Z", "+00:00")) for r in rows)
            self.assertEqual(
                self.db.available(collection, self.snapshot.content_hash, earliest - timedelta(seconds=1)), [])
            self.assertGreaterEqual(
                len(self.db.available(collection, self.snapshot.content_hash, earliest)), 1)

    def test_action_fields_preserved_exactly(self) -> None:
        split = next(r for r in self.snapshot.payload["actions"] if r["kind"] == "split")
        stored = next(r for r in self.db.available("actions", self.snapshot.content_hash, self.snapshot.as_of)
                      if r["action_id"] == split["action_id"])
        self.assertEqual(Decimal(stored["ratio"]), Decimal(str(split["ratio"])))
        self.assertIsNone(stored["cash_per_share"])

    def test_membership_open_interval_and_instrument_filter(self) -> None:
        rows = self.db.available("memberships", self.snapshot.content_hash, self.snapshot.as_of,
                                 instrument_id="SYN-001")
        self.assertTrue(rows)
        self.assertTrue(all(r["instrument_id"] == "SYN-001" for r in rows))
        self.assertIn(None, [r["valid_to"] for r in rows])

    def test_unknown_collection_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self.db.available("orders", self.snapshot.content_hash, T0)

    def trace(self, **overrides):
        values = dict(run_id="R1", decision_at=T0, instrument_id="SYN-001", eligible=True,
                      reason="ok", selected=True, portfolio_reason="targets_formed",
                      outcome="ORDER_CREATED", input_keys=["bar:b", "action:a"],
                      input_max_available_at=T0 - timedelta(hours=1), score="1.5", rank=1,
                      target_weight="0.2", order_id="O-SYN-001")
        values.update(overrides)
        self.db.insert_decision_trace(**values)

    def test_decision_trace_valid_row(self) -> None:
        self.trace()
        row = self.db.connection.execute("SELECT * FROM decision_trace").fetchone()
        self.assertEqual(row["input_keys"], '["action:a","bar:b"]')
        self.assertEqual(Decimal(row["score"]), Decimal("1.5"))

    def test_decision_trace_rejects_future_inputs(self) -> None:
        with self.assertRaises(StorageError):
            self.trace(input_max_available_at=T0 + timedelta(seconds=1))

    def test_decision_trace_rejects_incoherent_rows(self) -> None:
        cases = [
            dict(reason="free text"),
            dict(rank=None),
            dict(outcome="NOT_SELECTED"),
            dict(order_id=None),
            dict(order_id="O-MISSING"),
            dict(eligible=False, outcome="INELIGIBLE", selected=True),
            dict(eligible=False, outcome="INELIGIBLE", selected=False, score="1", rank=None, order_id=None),
            dict(eligible=True, outcome="INELIGIBLE", selected=False, rank=None, score="1", order_id=None),
            dict(portfolio_reason="other"),
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(StorageError):
                self.trace(**case)

    def test_ineligible_row_with_nulls_is_valid(self) -> None:
        self.trace(instrument_id="SYN-002", eligible=False, reason="low_price", selected=False,
                   outcome="INELIGIBLE", score=None, rank=None, order_id=None, target_weight=None,
                   portfolio_reason="no_eligible", input_max_available_at=None)

    def test_decision_trace_is_append_only(self) -> None:
        self.trace()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.connection.execute("DELETE FROM decision_trace")

    def test_existing_database_gains_new_tables(self) -> None:
        import tempfile
        from qtre.storage.schema import TABLES
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "old.db")
            old = sqlite3.connect(path)
            for name in ("snapshot", "bar"):
                old.execute(TABLES[name])
            old.commit()
            old.close()
            upgraded = Storage(path)
            names = {r[0] for r in upgraded.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            upgraded.close()
        self.assertTrue({"open_quote", "corporate_action", "membership",
                         "symbol_history", "decision_trace"} <= names)

    def test_schema_two_delisting_exit_cash_preserved(self) -> None:
        import json
        payload = json.loads((EXAMPLES / "synthetic_adverse_v1.json").read_text())
        payload["schema_version"] = 2
        payload["snapshot_id"] = "v2-delisting"
        for collection in payload:
            if isinstance(payload[collection], list):
                for row in payload[collection]:
                    if isinstance(row, dict) and "snapshot_id" in row:
                        row["snapshot_id"] = "v2-delisting"
        last_session = payload["calendar"]["sessions"][-1]["session"]
        payload["actions"].append({
            "action_id": "A-DELIST", "instrument_id": "SYN-001", "kind": "delisting",
            "announced_at": "2025-01-30T18:00:00Z", "ex_session": last_session,
            "pay_session": last_session, "exit_cash_per_share": "7.25",
            "source_id": "synthetic-fixture", "source_version": "1", "snapshot_id": "v2-delisting",
            "observed_at": "2025-01-30T18:00:00Z", "available_at": "2025-01-30T18:01:00Z",
            "ingested_at": "2025-01-30T18:02:00Z"})
        from qtre.data.snapshot import parse_snapshot
        snapshot = parse_snapshot(payload)
        self.db.insert_snapshot(snapshot)
        stored = next(r for r in self.db.available("actions", snapshot.content_hash, snapshot.as_of)
                      if r["action_id"] == "A-DELIST")
        self.assertEqual(Decimal(stored["exit_cash_per_share"]), Decimal("7.25"))

    def test_optional_record_session_and_successor_are_preserved(self) -> None:
        import json
        from qtre.data.snapshot import parse_snapshot
        payload = json.loads((EXAMPLES / "synthetic_adverse_v1.json").read_text())
        payload["snapshot_id"] = "optional-fields"
        for collection in payload.values():
            if isinstance(collection, list):
                for row in collection:
                    if isinstance(row, dict) and "snapshot_id" in row:
                        row["snapshot_id"] = "optional-fields"
        split = next(r for r in payload["actions"] if r["kind"] == "split")
        split["record_session"] = split["ex_session"]
        split["successor_id"] = "SYN-NEW"
        snapshot = parse_snapshot(payload)
        self.db.insert_snapshot(snapshot)
        stored = next(r for r in self.db.available("actions", snapshot.content_hash, snapshot.as_of)
                      if r["action_id"] == split["action_id"])
        self.assertEqual(stored["record_session"], split["ex_session"])
        self.assertEqual(stored["successor_id"], "SYN-NEW")

    def test_trace_must_match_its_order_decision_and_instrument(self) -> None:
        with self.assertRaises(StorageError):
            self.trace(decision_at=T0 + timedelta(days=1), input_max_available_at=T0)
        with self.assertRaises(StorageError):
            self.trace(instrument_id="SYN-002")
        self.trace()
