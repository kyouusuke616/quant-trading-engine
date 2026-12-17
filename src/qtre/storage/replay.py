from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
import json
from typing import Any, Mapping

from qtre.reporting.f1_trail import TRAIL_SCHEMA_VERSION, build_decision_trace, build_order_attempts
from qtre.storage.repository import Storage, StorageError, parse_instant

CENT = Decimal("0.01")


def _cent(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _d(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _iso(value: str | None) -> str | None:
    return None if value is None else parse_instant(value).isoformat()


def _rows(storage: Storage, sql: str, *params: Any) -> list[Any]:
    return storage.connection.execute(sql, params).fetchall()


def verify_run(storage: Storage, run_id: str) -> None:
    problems: list[str] = []
    run = storage.connection.execute("SELECT * FROM run WHERE run_id = ?", (run_id,)).fetchone()
    if run is None:
        raise StorageError(f"unknown run {run_id}")
    manifest = json.loads(run["config_json"])
    initial_cash = Decimal(manifest["config"]["initial_cash"])
    _check_attempts(storage, run_id, problems)
    _check_fills(storage, run_id, problems)
    _check_ledger(storage, run_id, initial_cash, problems)
    _check_nav(storage, run_id, initial_cash, problems)
    _check_trace(storage, run_id, manifest.get("control_id") == "equal_weight", problems)
    if problems:
        raise StorageError("; ".join(problems))


def _check_attempts(storage: Storage, run_id: str, problems: list[str]) -> None:
    orders = {r["order_id"]: r for r in _rows(storage, "SELECT * FROM orders WHERE run_id = ?", run_id)}
    by_order: dict[str, list[Any]] = {}
    for row in _rows(storage, "SELECT * FROM order_attempt WHERE run_id = ? ORDER BY order_id, seq", run_id):
        by_order.setdefault(row["order_id"], []).append(row)
    for order_id, order in orders.items():
        attempts = by_order.get(order_id, [])
        if [a["seq"] for a in attempts] != list(range(len(attempts))) or not attempts:
            problems.append(f"{order_id}: attempts are not a contiguous sequence from 0")
            continue
        if attempts[0]["quantity"] != order["quantity"] or attempts[0]["at"] != order["decision_at"]:
            problems.append(f"{order_id}: creation attempt differs from the order")
        done = 0
        for attempt in attempts:
            if attempt["seq"] and attempt["at"] <= order["decision_at"]:
                problems.append(f"{order_id}: transition not after decision_at")
            if attempt["filled"] < done:
                problems.append(f"{order_id}: filled quantity decreased")
            done = attempt["filled"]
        fills = _rows(storage, "SELECT quantity FROM fill WHERE run_id = ? AND order_id = ?", run_id, order_id)
        if sum(f["quantity"] for f in fills) != done:
            problems.append(f"{order_id}: fills do not add up to the last attempt")
    for order_id in set(by_order) - set(orders):
        problems.append(f"{order_id}: attempts without an order")


def _check_fills(storage: Storage, run_id: str, problems: list[str]) -> None:
    plain = {(r["order_id"], r["filled_at"][:10]): r["quantity"]
             for r in _rows(storage, "SELECT order_id, filled_at, quantity FROM fill WHERE run_id = ?", run_id)}
    details = _rows(storage, "SELECT * FROM fill_detail WHERE run_id = ?", run_id)
    if {(r["order_id"], r["session"]): r["quantity"] for r in details} != plain:
        problems.append("fill and fill_detail disagree")
    for r in details:
        reference, notional = Decimal(r["reference_notional"]), Decimal(r["notional_brl"])
        spread, slip, fees = Decimal(r["spread_cost"]), Decimal(r["slippage_cost"]), Decimal(r["fees"])
        if r["side"] == "BUY":
            ok = (reference + spread + slip == notional and notional + fees == Decimal(r["cash_debit"]))
        else:
            credit = Decimal(r["cash_credit"])
            ok = (reference - spread - slip == notional and notional - fees == credit
                  and Decimal(r["realized_pnl"]) == credit - Decimal(r["basis_removed"]))
        if not ok:
            problems.append(f"{r['fill_id']}: cost decomposition does not reconcile")


def _check_ledger(storage: Storage, run_id: str, initial_cash: Decimal, problems: list[str]) -> None:
    cash = initial_cash
    fills = {r["fill_id"]: r for r in _rows(storage, "SELECT * FROM fill_detail WHERE run_id = ?", run_id)}
    for row in _rows(storage, "SELECT * FROM ledger_event WHERE run_id = ? ORDER BY seq", run_id):
        cash += Decimal(row["cash_delta"])
        if cash != Decimal(row["cash_brl"]):
            problems.append(f"ledger {row['seq']}: cash does not follow the previous balance")
            cash = Decimal(row["cash_brl"])
        fill = fills.get(row["event_id"])
        if row["kind"] in ("buy", "sell") and fill is None:
            problems.append(f"ledger {row['seq']}: no fill for {row['event_id']}")
        elif fill is not None:
            expected = -Decimal(fill["cash_debit"]) if fill["side"] == "BUY" else Decimal(fill["cash_credit"])
            if expected != Decimal(row["cash_delta"]):
                problems.append(f"ledger {row['seq']}: cash_delta differs from its fill")


def _check_nav(storage: Storage, run_id: str, initial_cash: Decimal, problems: list[str]) -> None:
    ledger = _rows(storage, "SELECT session, cash_brl FROM ledger_event WHERE run_id = ? ORDER BY seq", run_id)
    for nav in _rows(storage, "SELECT * FROM nav WHERE run_id = ? ORDER BY session", run_id):
        detail = storage.connection.execute(
            "SELECT * FROM nav_detail WHERE run_id = ? AND session = ?", (run_id, nav["session"])).fetchone()
        if detail is None:
            problems.append(f"nav {nav['session']}: missing detail")
            continue
        known = [Decimal(e["cash_brl"]) for e in ledger if e["session"] <= nav["session"]]
        if Decimal(nav["cash"]) != (known[-1] if known else initial_cash):
            problems.append(f"nav {nav['session']}: cash differs from the ledger")
        marks = _rows(storage, "SELECT quantity, price FROM nav_mark WHERE run_id = ? AND session = ?",
                      run_id, nav["session"])
        missing = json.loads(detail["missing_marks"])
        if nav["status"] == "NAV_INCOMPLETO":
            if nav["nav"] is not None or detail["positions_value_brl"] is not None or not missing:
                problems.append(f"nav {nav['session']}: incomplete NAV must have no value and missing marks")
            continue
        value = _cent(sum((m["quantity"] * Decimal(m["price"]) for m in marks), Decimal(0)))
        if missing or _d(detail["positions_value_brl"]) != value:
            problems.append(f"nav {nav['session']}: positions value does not match its marks")
        if _d(nav["nav"]) != _cent(Decimal(nav["cash"]) + Decimal(detail["receivable_brl"]) + value):
            problems.append(f"nav {nav['session']}: NAV is not cash + receivable + positions")


def _check_trace(storage: Storage, run_id: str, equal_weight: bool, problems: list[str]) -> None:
    rows = _rows(storage, "SELECT * FROM decision_trace WHERE run_id = ? ORDER BY decision_at, instrument_id", run_id)
    traced = {r["order_id"] for r in rows if r["order_id"]}
    stored = {r["order_id"] for r in _rows(storage, "SELECT order_id FROM orders WHERE run_id = ?", run_id)}
    if traced != stored:
        problems.append("trace and orders disagree on order ids")
    by_decision: dict[str, list[Any]] = {}
    for r in rows:
        by_decision.setdefault(r["decision_at"], []).append(r)
    for decision, group in by_decision.items():
        eligible = [r for r in group if r["eligible"]]
        ranks = sorted(r["rank"] for r in eligible)
        if ranks != list(range(1, len(eligible) + 1)):
            problems.append(f"{decision}: ranks are not 1..n among eligible rows")
            continue
        order = sorted(eligible, key=lambda r: r["rank"])
        key = ((lambda r: r["instrument_id"]) if equal_weight
               else (lambda r: (-Decimal(r["score"]), r["instrument_id"])))
        if [r["instrument_id"] for r in order] != [r["instrument_id"] for r in sorted(eligible, key=key)]:
            problems.append(f"{decision}: ranking differs from the score order")


def compare_with_result(storage: Storage, result: Mapping[str, Any]) -> None:
    run_id = result["manifest"]["run_id"]
    expected_trace = list(build_decision_trace(result))
    stored_trace = [
        {"trail_schema_version": TRAIL_SCHEMA_VERSION, "run_id": r["run_id"],
         "decision_id": _iso(r["decision_at"]), "decision_at": _iso(r["decision_at"]),
         "instrument_id": r["instrument_id"], "feature_end_session": r["feature_end_session"],
         "input_max_available_at": _iso(r["input_max_available_at"]),
         "eligible": bool(r["eligible"]), "reason": r["reason"], "score": r["score"],
         "rank": r["rank"], "selected": bool(r["selected"]),
         "portfolio_reason": r["portfolio_reason"], "target_weight": r["target_weight"],
         "outcome": r["outcome"], "order_id": r["order_id"],
         "input_keys": json.loads(r["input_keys"])}
        for r in _rows(storage, "SELECT * FROM decision_trace WHERE run_id = ? ORDER BY decision_at, instrument_id", run_id)
    ]
    if stored_trace != expected_trace:
        raise StorageError("stored decision_trace differs from the result")
    keys = ("order_id", "instrument_id", "decision_id", "seq", "at", "status", "reason",
            "quantity", "filled", "remaining")
    expected = [{k: row[k] for k in keys} for row in build_order_attempts(result)]
    stored = [
        {"order_id": r["order_id"], "instrument_id": r["instrument_id"],
         "decision_id": _iso(r["decision_at"]), "seq": r["seq"], "at": _iso(r["at"]),
         "status": r["status"], "reason": r["reason"], "quantity": r["quantity"],
         "filled": r["filled"], "remaining": r["remaining"]}
        for r in _rows(storage, "SELECT a.*, o.instrument_id, o.decision_at FROM order_attempt a "
                       "JOIN orders o USING (run_id, order_id) WHERE a.run_id = ? "
                       "ORDER BY a.order_id, a.seq", run_id)
    ]
    if stored != expected:
        raise StorageError("stored order_attempts differ from the result")
