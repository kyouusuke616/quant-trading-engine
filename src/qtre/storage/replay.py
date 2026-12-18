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
    _check_fills(storage, run_id, run["content_hash"], manifest["config"], problems)
    _check_ledger(storage, run_id, initial_cash, problems)
    _check_nav(storage, run_id, run["content_hash"], initial_cash, problems)
    _check_trace(storage, run_id, manifest.get("control_id"), problems)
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


def _quote(opening: Decimal, quantity: int, side: str, config: Mapping[str, str]) -> dict[str, Decimal]:
    spread = Decimal(config["half_spread_bps"]) / 10000
    slippage = Decimal(config["slippage_bps"]) / 10000
    sign = 1 if side == "BUY" else -1
    price = opening * (1 + sign * (spread + slippage))
    base = _cent(opening * quantity)
    notional = _cent(price * quantity)
    gap = notional - base if side == "BUY" else base - notional
    spread_cost = min(gap, _cent(opening * quantity * spread))
    return {"price": price, "reference_notional": base, "notional_brl": notional,
            "spread_cost": spread_cost, "slippage_cost": gap - spread_cost,
            "fees": _cent(notional * Decimal(config["fees_bps"]) / 10000)}


def _check_fills(storage: Storage, run_id: str, content_hash: str, config: Mapping[str, str],
                 problems: list[str]) -> None:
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
        quote = storage.connection.execute(
            "SELECT open_price, tradable, observed_at, available_at FROM open_quote WHERE content_hash = ? AND instrument_id = ? AND session = ?",
            (content_hash, r["instrument_id"], r["session"])).fetchone()
        if quote is None or not quote["tradable"] or Decimal(quote["open_price"]) != Decimal(r["reference_price"]):
            problems.append(f"{r['fill_id']}: reference price is not the stored tradable open")
            continue
        expected = _quote(Decimal(quote["open_price"]), r["quantity"], r["side"], config)
        stored = {k: Decimal(r[k]) for k in expected if k != "price"}
        fill = storage.connection.execute(
            "SELECT price, filled_at FROM fill WHERE run_id = ? AND order_id = ? AND substr(filled_at, 1, 10) = ?",
            (run_id, r["order_id"], r["session"])).fetchone()
        if fill is not None:
            _check_execution_time(storage, run_id, r, quote, fill["filled_at"], problems)
        stored["price"] = Decimal(fill["price"]) if fill else Decimal(-1)
        if stored != expected:
            problems.append(f"{r['fill_id']}: price or costs differ from an independent recomputation")


def _check_execution_time(storage: Storage, run_id: str, detail: Any, quote: Any, filled_at: str,
                          problems: list[str]) -> None:
    name = detail["fill_id"]
    decision = storage.connection.execute(
        "SELECT decision_at FROM orders WHERE run_id = ? AND order_id = ?",
        (run_id, detail["order_id"])).fetchone()["decision_at"]
    event = storage.connection.execute(
        "SELECT 1 FROM order_attempt WHERE run_id = ? AND order_id = ? AND seq > 0 AND at = ? "
        "AND status IN ('FILLED', 'PENDING')", (run_id, detail["order_id"], filled_at)).fetchone()
    if event is None:
        problems.append(f"{name}: no order-attempt transition at the fill time")
    if filled_at <= decision:
        problems.append(f"{name}: fill is not after the decision")
    if quote["available_at"] > filled_at or detail["input_available_at"] != quote["available_at"]:
        problems.append(f"{name}: execution input was not available at the fill time")
    if filled_at < quote["observed_at"]:
        problems.append(f"{name}: fill precedes the observed open")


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


def _check_nav(storage: Storage, run_id: str, content_hash: str, initial_cash: Decimal,
               problems: list[str]) -> None:
    ledger = _rows(storage, "SELECT session, cash_brl FROM ledger_event WHERE run_id = ? ORDER BY seq", run_id)
    ledger_positions = _rows(
        storage, "SELECT session, instrument_id, quantity FROM ledger_event WHERE run_id = ? ORDER BY seq", run_id)
    for nav in _rows(storage, "SELECT * FROM nav WHERE run_id = ? ORDER BY session", run_id):
        detail = storage.connection.execute(
            "SELECT * FROM nav_detail WHERE run_id = ? AND session = ?", (run_id, nav["session"])).fetchone()
        if detail is None:
            problems.append(f"nav {nav['session']}: missing detail")
            continue
        known = [Decimal(e["cash_brl"]) for e in ledger if e["session"] <= nav["session"]]
        if Decimal(nav["cash"]) != (known[-1] if known else initial_cash):
            problems.append(f"nav {nav['session']}: cash differs from the ledger")
        marks = _rows(storage, "SELECT instrument_id, quantity, price FROM nav_mark WHERE run_id = ? AND session = ?",
                      run_id, nav["session"])
        missing = json.loads(detail["missing_marks"])
        held: dict[str, int] = {}
        for e in ledger_positions:
            if e["session"] <= nav["session"]:
                held[e["instrument_id"]] = e["quantity"]
        owned = {ident for ident, quantity in held.items() if quantity > 0}
        if {m["instrument_id"] for m in marks} | set(missing) != owned:
            problems.append(f"nav {nav['session']}: marks and missing marks do not cover the ledger positions")
        for m in marks:
            bar = storage.connection.execute(
                "SELECT close FROM bar WHERE content_hash = ? AND instrument_id = ? AND session = ?",
                (content_hash, m["instrument_id"], nav["session"])).fetchone()
            if held.get(m["instrument_id"]) != m["quantity"] or bar is None or Decimal(bar["close"]) != Decimal(m["price"]):
                problems.append(f"nav {nav['session']}: mark for {m['instrument_id']} differs from ledger or bar")
        if nav["status"] == "NAV_INCOMPLETO":
            if nav["nav"] is not None or detail["positions_value_brl"] is not None or not missing:
                problems.append(f"nav {nav['session']}: incomplete NAV must have no value and missing marks")
            continue
        value = _cent(sum((m["quantity"] * Decimal(m["price"]) for m in marks), Decimal(0)))
        if missing or _d(detail["positions_value_brl"]) != value:
            problems.append(f"nav {nav['session']}: positions value does not match its marks")
        if _d(nav["nav"]) != _cent(Decimal(nav["cash"]) + Decimal(detail["receivable_brl"]) + value):
            problems.append(f"nav {nav['session']}: NAV is not cash + receivable + positions")


def _expected_portfolio_reason(control_id: str | None, eligible: int) -> str:
    if control_id == "cash":
        return "cash_control"
    if control_id == "equal_weight":
        return "targets_formed" if eligible else "no_eligible"
    return "targets_formed" if eligible >= 5 else "fewer_than_five_eligible"


def _check_trace(storage: Storage, run_id: str, control_id: str | None, problems: list[str]) -> None:
    equal_weight = control_id == "equal_weight"
    rows = _rows(storage, "SELECT * FROM decision_trace WHERE run_id = ? ORDER BY decision_at, instrument_id", run_id)
    orders = {r["order_id"]: r for r in _rows(storage, "SELECT * FROM orders WHERE run_id = ?", run_id)}
    if {r["order_id"] for r in rows if r["order_id"]} != set(orders):
        problems.append("trace and orders disagree on order ids")
    by_decision: dict[str, list[Any]] = {}
    for r in rows:
        by_decision.setdefault(r["decision_at"], []).append(r)
    for decision, group in by_decision.items():
        eligible = [r for r in group if r["eligible"]]
        key = ((lambda r: r["instrument_id"]) if equal_weight
               else (lambda r: (-Decimal(r["score"]), r["instrument_id"])))
        ranked = sorted(eligible, key=key)
        if sorted(r["rank"] for r in eligible) != list(range(1, len(eligible) + 1)) or \
                [r["instrument_id"] for r in sorted(eligible, key=lambda r: r["rank"])] != [r["instrument_id"] for r in ranked]:
            problems.append(f"{decision}: ranking differs from the score order")
            continue
        reasons = {r["portfolio_reason"] for r in group}
        expected = _expected_portfolio_reason(control_id, len(eligible))
        if reasons != {expected}:
            problems.append(f"{decision}: portfolio_reason {sorted(reasons)} differs from the rule ({expected})")
            continue
        formed = expected == "targets_formed"
        chosen = {r["instrument_id"] for r in (ranked if equal_weight else ranked[:10])} if formed else set()
        for r in group:
            if bool(r["selected"]) != (r["instrument_id"] in chosen):
                problems.append(f"{decision}/{r['instrument_id']}: selection differs from the top-10 rule")
            order_id = r["order_id"]
            if order_id:
                outcome = "ORDER_CREATED"
            elif not r["eligible"]:
                outcome = "INELIGIBLE"
            elif not formed:
                outcome = "PORTFOLIO_NOT_FORMED"
            elif r["selected"]:
                outcome = "ZERO_QUANTITY"
            else:
                outcome = "NOT_SELECTED"
            if r["outcome"] != outcome:
                problems.append(f"{decision}/{r['instrument_id']}: outcome {r['outcome']} should be {outcome}")
            if order_id and not r["selected"]:
                problems.append(f"{decision}/{r['instrument_id']}: order created for a row that was not selected")
            if (r["target_weight"] is None) == bool(order_id):
                problems.append(f"{decision}/{r['instrument_id']}: target_weight must be set exactly when an order exists")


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
    inputs = {r["order_id"]: json.loads(r["input_keys"])
              for r in _rows(storage, "SELECT * FROM order_input WHERE run_id = ?", run_id)}
    keys = ("order_id", "instrument_id", "decision_id", "seq", "at", "status", "reason",
            "quantity", "filled", "remaining", "input_keys")
    expected = [{k: row[k] for k in keys} for row in build_order_attempts(result)]
    stored = [
        {"order_id": r["order_id"], "instrument_id": r["instrument_id"],
         "decision_id": _iso(r["decision_at"]), "seq": r["seq"], "at": _iso(r["at"]),
         "status": r["status"], "reason": r["reason"], "quantity": r["quantity"],
         "filled": r["filled"], "remaining": r["remaining"],
         "input_keys": inputs.get(r["order_id"], []) if r["seq"] == 0 else []}
        for r in _rows(storage, "SELECT a.*, o.instrument_id, o.decision_at FROM order_attempt a "
                       "JOIN orders o USING (run_id, order_id) WHERE a.run_id = ? "
                       "ORDER BY a.order_id, a.seq", run_id)
    ]
    if stored != expected:
        raise StorageError("stored order_attempts differ from the result")
