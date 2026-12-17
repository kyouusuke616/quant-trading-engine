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
