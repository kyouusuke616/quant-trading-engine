from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import sqlite3
from typing import Any

from qtre.data.snapshot import Snapshot
from qtre.storage.schema import STATEMENTS

AVAILABLE_TABLES = {
    "bars": "bar",
    "opens": "open_quote",
    "actions": "corporate_action",
    "memberships": "membership",
    "symbols": "symbol_history",
}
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
        self._depth = 0
        with self.connection:
            for statement in STATEMENTS:
                self.connection.execute(statement)

    def close(self) -> None:
        self.connection.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._depth:
            yield
            return
        self._depth += 1
        try:
            with self.connection:
                yield
        except sqlite3.IntegrityError as error:
            raise StorageError(str(error)) from error
        finally:
            self._depth -= 1

    def _insert(self, sql: str, values: tuple[Any, ...]) -> None:
        with self.transaction():
            self.connection.execute(sql, values)

    def has_snapshot(self, content_hash: str) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM snapshot WHERE content_hash = ?", (content_hash,)
        ).fetchone() is not None

    def insert_snapshot(self, snapshot: Snapshot) -> None:
        payload = snapshot.payload
        h = snapshot.content_hash
        statements: list[tuple[str, list[tuple[Any, ...]]]] = [
            ("bar", [
                (h, r["instrument_id"], r["session"],
                 format_decimal(r["open"]), format_decimal(r["high"]),
                 format_decimal(r["low"]), format_decimal(r["close"]),
                 r["volume_shares"], format_decimal(r["volume_brl"]), r["currency"],
                 *_provenance(r))
                for r in payload["bars"]]),
            ("open_quote", [
                (h, r["instrument_id"], r["session"], format_decimal(r["open_price"]),
                 r["currency"], int(r["tradable"]), *_provenance(r))
                for r in payload["opens"]]),
            ("corporate_action", [
                (h, r["action_id"], r["instrument_id"], r["kind"],
                 format_instant(_to_datetime(r["announced_at"])), r["ex_session"],
                 _optional_decimal(r, "ratio"), _optional_decimal(r, "cash_per_share"),
                 r.get("pay_session"), _optional_decimal(r, "exit_cash_per_share"),
                 r.get("record_session"), r.get("successor_id"),
                 *_provenance(r))
                for r in payload["actions"]]),
            ("membership", [
                (h, r["instrument_id"], r["valid_from"], r["valid_to"], r["status"],
                 r["reason"], *_provenance(r))
                for r in payload["memberships"]]),
            ("symbol_history", [
                (h, r["instrument_id"], r["ticker"], r["valid_from"], r["valid_to"],
                 *_provenance(r))
                for r in payload["symbols"]]),
        ]
        with self.transaction():
            self.connection.execute(
                "INSERT INTO snapshot VALUES (?, ?, ?, ?)",
                (h, snapshot.snapshot_id, format_instant(snapshot.as_of), snapshot.calendar_id),
            )
            for table, rows in statements:
                if rows:
                    marks = ", ".join("?" * len(rows[0]))
                    self.connection.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)

    def available(self, collection: str, content_hash: str, decision_at: datetime, *,
                  instrument_id: str | None = None) -> list[dict[str, Any]]:
        table = AVAILABLE_TABLES.get(collection)
        if table is None:
            raise StorageError(f"unknown collection: {collection}")
        sql = f"SELECT * FROM {table} WHERE content_hash = ? AND available_at <= ?"
        params: list[Any] = [content_hash, format_instant(decision_at)]
        if instrument_id is not None:
            sql += " AND instrument_id = ?"
            params.append(instrument_id)
        order = "session, instrument_id" if collection in ("bars", "opens") else "instrument_id, valid_from" \
            if collection in ("memberships", "symbols") else "ex_session, action_id"
        return [dict(row) for row in self.connection.execute(f"{sql} ORDER BY {order}", params)]

    def bars_available(self, content_hash: str, decision_at: datetime, *,
                       instrument_id: str | None = None) -> list[dict[str, Any]]:
        return self.available("bars", content_hash, decision_at, instrument_id=instrument_id)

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

    def insert_decision_trace(self, *, run_id: str, decision_at: datetime, instrument_id: str,
                              eligible: bool, reason: str, selected: bool, portfolio_reason: str,
                              outcome: str, input_keys: list[str],
                              feature_end_session: str | None = None,
                              input_max_available_at: datetime | None = None,
                              score: Any = None, rank: int | None = None,
                              target_weight: Any = None, order_id: str | None = None) -> None:
        decision = format_instant(decision_at)
        known = None if input_max_available_at is None else format_instant(input_max_available_at)
        if known is not None and known > decision:
            raise StorageError("input_max_available_at is after decision_at")
        if order_id is not None:
            order = self.connection.execute(
                "SELECT decision_at, instrument_id FROM orders WHERE run_id = ? AND order_id = ?",
                (run_id, order_id)).fetchone()
            if order is None:
                raise StorageError("unknown order")
            if order["decision_at"] != decision or order["instrument_id"] != instrument_id:
                raise StorageError("trace row does not match the decision and instrument of its order")
        self._insert(
            "INSERT INTO decision_trace VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, decision, instrument_id, feature_end_session, known, int(eligible), reason,
             None if score is None else format_decimal(score, allow_negative=True), rank,
             int(selected), portfolio_reason,
             None if target_weight is None else format_decimal(target_weight),
             outcome, order_id, json.dumps(sorted(input_keys), separators=(",", ":"))),
        )

    def insert_order_input(self, *, run_id: str, order_id: str, input_keys: list[str]) -> None:
        self._insert(
            "INSERT INTO order_input VALUES (?, ?, ?)",
            (run_id, order_id, json.dumps(sorted(input_keys), separators=(",", ":"))),
        )

    def insert_fill_detail(self, *, run_id: str, fill: Mapping[str, Any], side: str) -> None:
        def money(key: str) -> str | None:
            return None if fill.get(key) is None else format_decimal(fill[key], allow_negative=True)
        self._insert(
            "INSERT INTO fill_detail VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, fill["fill_id"], fill["order_id"], fill["instrument_id"], fill["session"],
             side, fill["quantity"], money("reference_price"), money("reference_notional"),
             money("notional_brl"), money("spread_cost"), money("slippage_cost"), money("fees"),
             money("cash_debit"), money("cash_credit"), money("basis_removed"),
             money("realized_pnl"), fill["source_key"],
             format_instant(fill["input_available_at"]), fill["model_id"]),
        )

    def insert_ledger_event(self, *, run_id: str, seq: int, row: Mapping[str, Any]) -> None:
        def money(key: str) -> str | None:
            return None if row.get(key) is None else format_decimal(row[key], allow_negative=True)
        self._insert(
            "INSERT INTO ledger_event VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, seq, row["event_id"], row["session"], row["kind"], row["instrument_id"],
             row["quantity"], money("cost_basis"), money("cash_delta"), money("cash_brl"),
             money("receivable_brl"), money("basis_removed"), money("realized_pnl")),
        )

    def insert_nav_detail(self, *, run_id: str, row: Mapping[str, Any]) -> None:
        value = row["positions_value_brl"]
        self._insert(
            "INSERT INTO nav_detail VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, row["session"], format_instant(row["valued_at"]),
             format_decimal(row["receivable_brl"]),
             None if value is None else format_decimal(value),
             json.dumps(sorted(row["missing_marks"]), separators=(",", ":"))),
        )
        for ident, mark in sorted(row["marks"].items()):
            self._insert(
                "INSERT INTO nav_mark VALUES (?, ?, ?, ?, ?, ?)",
                (run_id, row["session"], ident, mark["quantity"],
                 format_decimal(mark["price"]), mark["source_key"]),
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


def _provenance(row: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    return (row["source_id"], row["source_version"],
            format_instant(_to_datetime(row["observed_at"])),
            format_instant(_to_datetime(row["available_at"])),
            format_instant(_to_datetime(row["ingested_at"])))


def _optional_decimal(row: Mapping[str, Any], key: str) -> str | None:
    return format_decimal(row[key]) if key in row and row[key] is not None else None


def _to_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
