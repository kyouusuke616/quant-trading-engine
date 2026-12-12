"""E1b: derive decision_trace / order_attempts from an F1 result (read-only).

Implements ``docs/contrato-trilha-decisao-v1.md``. The functions only *read* the
dict returned by ``run_f1`` / ``run_f1_monthly``; they never recompute scores,
targets, quantities or cash, and never mutate the result. Engine output (orders,
fills, ledger, NAV, run_id) is therefore identical with and without the trail.

Limits: ``order_attempts`` is rebuilt from creation, fills and the final state;
intermediate non-fill reasons (e.g. ``unavailable_or_untradable`` on a day with no
fill) are not recorded by the engine and so are not in the trail. Synthetic only.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Mapping, Sequence

TRAIL_SCHEMA_VERSION = 1
SIGNAL_REASONS = frozenset({
    "ok", "insufficient_membership_history", "missing_monthly_close", "low_price",
    "insufficient_liquidity", "incomplete_corporate_action",
    "missing_window_close", "zero_variance",
})
PORTFOLIO_REASONS = frozenset({"targets_formed", "fewer_than_five_eligible",
                               "no_eligible", "cash_control"})
STATUSES = frozenset({"PENDING", "FILLED", "EXPIRED", "CANCELLED"})
OUTCOMES = frozenset({"ORDER_CREATED", "NOT_SELECTED", "INELIGIBLE",
                      "PORTFOLIO_NOT_FORMED", "ZERO_QUANTITY"})


class TrailContractError(ValueError):
    """The result or a trail row violates the E1 contract."""


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _dec(value) -> str | None:
    return None if value is None else str(value)


def _portfolio_reasons(result: Mapping[str, Any]) -> dict[str, str]:
    """decision_at ISO -> portfolio_reason, from the manifest windows or the result."""
    manifest = result["manifest"]
    windows = manifest.get("decision_windows")
    if windows:
        return {w["decision_at"]: w["portfolio_reason"] for w in windows}
    return {manifest["decision_at"]: result["portfolio_reason"]}


def build_decision_trace(result: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    """One row per (decision, instrument), ordered by decision_at then instrument_id."""
    run_id = result["manifest"]["run_id"]
    reasons = _portfolio_reasons(result)
    orders: dict[tuple[str, str], str] = {}
    for order in result["orders"]:
        orders[(order["created_at"].isoformat(), order["instrument_id"])] = order["order_id"]
    by_decision: dict[str, list] = {}
    for signal in result["signals"]:
        by_decision.setdefault(signal.decision_at.isoformat(), []).append(signal)
    for key, _ in orders:
        if key not in by_decision:
            raise TrailContractError(f"orders created at {key} have no signals")
    rows = []
    for decision_at in sorted(by_decision):
        portfolio_reason = reasons.get(decision_at)
        if portfolio_reason not in PORTFOLIO_REASONS:
            raise TrailContractError(f"{decision_at}: unknown portfolio_reason {portfolio_reason!r}")
        signals = by_decision[decision_at]
        equal_weight = result["manifest"].get("control_id") == "equal_weight"
        eligible = sorted((s for s in signals if s.eligible),
                          key=(lambda s: s.instrument_id) if equal_weight
                          else (lambda s: (-s.score, s.instrument_id)))
        rank = {s.instrument_id: i for i, s in enumerate(eligible, 1)}
        top = eligible if equal_weight else eligible[:10]
        formed = portfolio_reason == "targets_formed"
        selected = {s.instrument_id for s in top} if formed else set()
        known = {s.instrument_id for s in signals}
        for (created, ident), _ in orders.items():
            if created == decision_at and ident not in known:
                raise TrailContractError(f"order for {ident} has no signal row at {decision_at}")
        for signal in sorted(signals, key=lambda s: s.instrument_id):
            if signal.reason not in SIGNAL_REASONS:
                raise TrailContractError(f"{signal.instrument_id}: reason {signal.reason!r}")
            order_id = orders.get((decision_at, signal.instrument_id))
            is_selected = signal.instrument_id in selected
            if order_id is not None:
                outcome = "ORDER_CREATED"
            elif not signal.eligible:
                outcome = "INELIGIBLE"
            elif not formed:
                outcome = "PORTFOLIO_NOT_FORMED"
            elif is_selected:
                outcome = "ZERO_QUANTITY"
            else:
                outcome = "NOT_SELECTED"
            target = next((o["target_weight"] for o in result["orders"]
                           if o["order_id"] == order_id), None)
            rows.append({
                "trail_schema_version": TRAIL_SCHEMA_VERSION, "run_id": run_id,
                "decision_id": decision_at, "decision_at": decision_at,
                "instrument_id": signal.instrument_id,
                "feature_end_session": signal.feature_end_session,
                "input_max_available_at": _iso(signal.input_max_available_at),
                "eligible": signal.eligible, "reason": signal.reason,
                "score": _dec(signal.score) if signal.eligible else None,
                "rank": rank.get(signal.instrument_id),
                "selected": is_selected, "portfolio_reason": portfolio_reason,
                "target_weight": _dec(target), "outcome": outcome, "order_id": order_id,
                "input_keys": sorted(signal.input_keys),
            })
    return tuple(rows)


def build_order_attempts(result: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    """One row per order and observable transition: creation, each fill, expiry."""
    run_id = result["manifest"]["run_id"]
    states = {s["order_id"]: s for s in result["order_states"]}
    fills: dict[str, list] = {}
    for fill in result["fills"]:
        fills.setdefault(fill["order_id"], []).append(fill)
    valued_at = {row["session"]: row["valued_at"] for row in result["nav"]}
    rows = []
    for order in sorted(result["orders"], key=lambda o: o["order_id"]):
        oid, quantity = order["order_id"], order["quantity"]
        decision_id = order["created_at"].isoformat()

        def row(seq, at, status, reason, filled, keys=()):
            rows.append({
                "trail_schema_version": TRAIL_SCHEMA_VERSION, "run_id": run_id,
                "order_id": oid, "instrument_id": order["instrument_id"],
                "decision_id": decision_id, "seq": seq, "at": at.isoformat(),
                "status": status, "reason": reason, "quantity": quantity,
                "filled": filled, "remaining": quantity - filled,
                "input_keys": sorted(keys)})

        row(0, order["created_at"], "PENDING", "awaiting_open", 0, order["input_keys"])
        state, done, seq = states[oid], 0, 1
        for fill in sorted(fills.get(oid, ()), key=lambda f: f["executed_at"]):
            done += fill["quantity"]
            complete = done == quantity
            row(seq, fill["executed_at"], "FILLED" if complete else "PENDING",
                "complete" if complete else "awaiting_open", done)
            seq += 1
        if state["status"] == "EXPIRED":
            row(seq, valued_at[order["expiry_session"]], "EXPIRED", state["reason"], done)
        elif state["status"] not in ("FILLED", "CANCELLED") or done != state["filled"]:
            raise TrailContractError(f"{oid}: final state does not match fills")
        elif state["status"] == "CANCELLED":
            row(seq, valued_at[order["expiry_session"]], "CANCELLED", state["reason"], done)
    return tuple(rows)


def to_jsonl(rows: Sequence[Mapping[str, Any]]) -> str:
    return "".join(_canon(r) + "\n" for r in rows)


def trail_manifest(result: Mapping[str, Any]) -> dict[str, Any]:
    """Hashes of both trail files. Kept outside the engine manifest: run_id is unchanged."""
    trace, attempts = build_decision_trace(result), build_order_attempts(result)
    sha = lambda text: hashlib.sha256(text.encode()).hexdigest()  # noqa: E731
    return {"trail_schema_version": TRAIL_SCHEMA_VERSION,
            "run_id": result["manifest"]["run_id"],
            "decision_trace_sha256": sha(to_jsonl(trace)), "decision_trace_rows": len(trace),
            "order_attempts_sha256": sha(to_jsonl(attempts)), "order_attempts_rows": len(attempts)}


def verify_trail(trace_text: str, attempts_text: str, result: Mapping[str, Any],
                 manifest: Mapping[str, Any] | None = None) -> None:
    """Replay the trail against the result; raise TrailContractError on any divergence."""
    sha = lambda text: hashlib.sha256(text.encode()).hexdigest()  # noqa: E731
    if manifest is not None:
        if sha(trace_text) != manifest["decision_trace_sha256"]:
            raise TrailContractError("decision_trace hash mismatch")
        if sha(attempts_text) != manifest["order_attempts_sha256"]:
            raise TrailContractError("order_attempts hash mismatch")
    trace = [json.loads(line) for line in trace_text.splitlines()]
    attempts = [json.loads(line) for line in attempts_text.splitlines()]
    decisions = {r["decision_id"]: datetime.fromisoformat(r["decision_at"]) for r in trace}
    for r in trace:
        if r["reason"] not in SIGNAL_REASONS or r["portfolio_reason"] not in PORTFOLIO_REASONS:
            raise TrailContractError(f"{r['instrument_id']}: reason outside enumeration")
        if r["outcome"] not in OUTCOMES:
            raise TrailContractError(f"{r['instrument_id']}: unknown outcome")
        d_at = decisions[r["decision_id"]]
        if r["input_max_available_at"] and datetime.fromisoformat(r["input_max_available_at"]) > d_at:
            raise TrailContractError(f"{r['instrument_id']}: input after decision_at")
        if r["selected"] and r["rank"] is None:
            raise TrailContractError(f"{r['instrument_id']}: selected without rank")
        if r["eligible"] is False and r["outcome"] not in ("INELIGIBLE", "ORDER_CREATED"):
            raise TrailContractError(f"{r['instrument_id']}: outcome incoherent with eligibility")
        if r["outcome"] == "ORDER_CREATED" and r["order_id"] is None:
            raise TrailContractError(f"{r['instrument_id']}: ORDER_CREATED without order_id")
    if sorted(trace, key=lambda r: (r["decision_at"], r["instrument_id"])) != trace:
        raise TrailContractError("decision_trace not in canonical order")
    orders = {o["order_id"]: o for o in result["orders"]}
    traced = {r["order_id"] for r in trace if r["order_id"]}
    if traced != set(orders):
        raise TrailContractError("trace and orders.jsonl disagree on order ids")
    first = {}
    for a in attempts:
        if a["status"] not in STATUSES or a["filled"] + a["remaining"] != a["quantity"]:
            raise TrailContractError(f"{a['order_id']}: inconsistent balance or status")
        if a["seq"] == 0:
            first[a["order_id"]] = a
        elif datetime.fromisoformat(a["at"]) <= datetime.fromisoformat(a["decision_id"]):
            raise TrailContractError(f"{a['order_id']}: transition not after decision_at")
    if set(first) != set(orders):
        raise TrailContractError("order_attempts must have exactly one seq=0 per order")
    for oid, a in first.items():
        if a["quantity"] != orders[oid]["quantity"]:
            raise TrailContractError(f"{oid}: quantity differs from orders")
    if sorted(attempts, key=lambda a: (a["order_id"], a["seq"])) != attempts:
        raise TrailContractError("order_attempts not in canonical order")
    # Independent replay: the trail must equal a fresh derivation from the result.
    if trace_text != to_jsonl(build_decision_trace(result)):
        raise TrailContractError("decision_trace differs from the result")
    if attempts_text != to_jsonl(build_order_attempts(result)):
        raise TrailContractError("order_attempts differs from the result")
