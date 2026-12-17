from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import sqlite3
from typing import Any

from qtre.data.snapshot import Snapshot
from qtre.storage.schema import STATEMENTS

EXPERIMENT_KINDS = ("HIPOTESE", "TENTATIVA", "SPLIT", "BASELINE")


class StorageError(ValueError):
    pass


def format_instant(value: datetime) -> str:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise StorageError("instant requires a timezone")
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_instant(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


def format_decimal(value: Any, *, allow_negative: bool = False) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise StorageError("expected decimal")
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise StorageError("expected decimal") from None
    if not number.is_finite() or (number < 0 and not allow_negative):
        raise StorageError("expected finite decimal")
    return str(number)


def parse_decimal(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


class Storage:
    def __init__(self, path: str = ":memory:") -> None:
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        exists = self.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'snapshot'"
        ).fetchone()
        if not exists:
            with self.connection:
                for statement in STATEMENTS:
                    self.connection.execute(statement)

    def close(self) -> None:
        self.connection.close()

    def _insert(self, sql: str, values: tuple[Any, ...]) -> None:
        try:
            with self.connection:
                self.connection.execute(sql, values)
        except sqlite3.IntegrityError as error:
            raise StorageError(str(error)) from error

    def insert_snapshot(self, snapshot: Snapshot) -> None:
        bars = [
            (
                snapshot.content_hash, row["instrument_id"], row["session"],
                format_decimal(row["open"]), format_decimal(row["high"]),
                format_decimal(row["low"]), format_decimal(row["close"]),
                row["volume_shares"], format_decimal(row["volume_brl"]), row["currency"],
                row["source_id"], row["source_version"],
                format_instant(_to_datetime(row["observed_at"])),
                format_instant(_to_datetime(row["available_at"])),
                format_instant(_to_datetime(row["ingested_at"])),
            )
            for row in snapshot.payload["bars"]
        ]
        try:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO snapshot VALUES (?, ?, ?, ?)",
                    (snapshot.content_hash, snapshot.snapshot_id,
                     format_instant(snapshot.as_of), snapshot.calendar_id),
                )
                self.connection.executemany(
                    "INSERT INTO bar VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", bars
                )
        except sqlite3.IntegrityError as error:
            raise StorageError(str(error)) from error

    def bars_available(self, content_hash: str, decision_at: datetime, *,
                       instrument_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM bar WHERE content_hash = ? AND available_at <= ?"
        params: list[Any] = [content_hash, format_instant(decision_at)]
        if instrument_id is not None:
            sql += " AND instrument_id = ?"
            params.append(instrument_id)
        rows = self.connection.execute(sql + " ORDER BY session, instrument_id", params)
        return [dict(row) for row in rows]

    def insert_run(self, *, run_id: str, content_hash: str, config: Mapping[str, Any],
                   code_commit: str, environment: str, started_at: datetime,
                   seed: int | None = None, seed_reason: str | None = None) -> None:
        config_json = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
        self._insert(
            "INSERT INTO run VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, content_hash, config_json,
             hashlib.sha256(config_json.encode("utf-8")).hexdigest(),
             code_commit, environment, seed, seed_reason, format_instant(started_at)),
        )

    def insert_order(self, *, run_id: str, order_id: str, instrument_id: str,
                     decision_at: datetime, side: str, quantity: int) -> None:
        self._insert(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, order_id, instrument_id, format_instant(decision_at), side, quantity),
        )

    def _decision_at(self, run_id: str, order_id: str) -> str:
        row = self.connection.execute(
            "SELECT decision_at FROM orders WHERE run_id = ? AND order_id = ?", (run_id, order_id)
        ).fetchone()
        if row is None:
            raise StorageError("unknown order")
        return row["decision_at"]

    def insert_order_attempt(self, *, run_id: str, order_id: str, seq: int, at: datetime,
                             status: str, reason: str, quantity: int,
                             filled: int, remaining: int) -> None:
        decision_at = self._decision_at(run_id, order_id)
        stamp = format_instant(at)
        if seq == 0 and stamp != decision_at:
            raise StorageError("creation attempt must occur at decision_at")
        if seq > 0 and stamp <= decision_at:
            raise StorageError("order attempt must be strictly after decision_at")
        self._insert(
            "INSERT INTO order_attempt VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, order_id, seq, stamp, status, reason, quantity, filled, remaining),
        )

    def insert_fill(self, *, run_id: str, order_id: str, filled_at: datetime, price: Any,
                    quantity: int, cost: Any, slippage: Any) -> None:
        stamp = format_instant(filled_at)
        if stamp <= self._decision_at(run_id, order_id):
            raise StorageError("fill must be strictly after decision_at")
        self._insert(
            "INSERT INTO fill VALUES (?, ?, ?, ?, ?, ?, ?)",
            (run_id, order_id, stamp, format_decimal(price), quantity,
             format_decimal(cost), format_decimal(slippage, allow_negative=True)),
        )

    def insert_nav(self, *, run_id: str, session: str, status: str,
                   cash: Any = None, nav: Any = None) -> None:
        self._insert(
            "INSERT INTO nav VALUES (?, ?, ?, ?, ?)",
            (run_id, session,
             None if cash is None else format_decimal(cash, allow_negative=True),
             None if nav is None else format_decimal(nav, allow_negative=True), status),
        )

    def log_experiment(self, *, kind: str, payload: Mapping[str, Any],
                       registered_at: datetime, run_id: str | None = None) -> None:
        if kind not in EXPERIMENT_KINDS:
            raise StorageError("unknown experiment kind")
        self._insert(
            "INSERT INTO experiment_log (run_id, kind, payload_json, registered_at) VALUES (?, ?, ?, ?)",
            (run_id, kind,
             json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False),
             format_instant(registered_at)),
        )

    def nav_series(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT session, cash, nav, status FROM nav WHERE run_id = ? ORDER BY session", (run_id,)
        )
        return [
            {"session": row["session"], "cash": parse_decimal(row["cash"]),
             "nav": parse_decimal(row["nav"]), "status": row["status"]}
            for row in rows
        ]


def _to_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
