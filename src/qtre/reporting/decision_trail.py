"""E1 decision trail: hash-chained, append-only audit log of existing outputs.

Observes and serialises signals/orders already produced by the engine; it never
recomputes scores or touches Decimal accounting. Decimals are stored as strings.
Synthetic data only; the hash chain detects accidental/naive tampering, it is
not a security mechanism against someone who rewrites the whole chain.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping, Sequence

SCHEMA_VERSION = "e1-decision-trail-v1"
GENESIS = "0" * 64


class TrailError(ValueError):
    pass


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def config_hash(config: Mapping[str, Any]) -> str:
    """SHA-256 of canonical JSON; Decimal values must already be strings."""
    return hashlib.sha256(_canon(config).encode()).hexdigest()


def _dec(value: Decimal | str | None) -> str | None:
    if value is None:
        return None
    d = Decimal(str(value))
    if not d.is_finite():
        raise TrailError("non-finite decimal")
    return str(d)


@dataclass(frozen=True)
class OrderRecord:
    asset: str
    side: str  # "BUY" | "SELL"
    quantity: Decimal | str
    planned_fill_date: str  # ISO date; must be after decision_at date (next open)


@dataclass(frozen=True)
class AssetDecision:
    asset: str
    eligible: bool
    reason: str  # enumerated by caller, e.g. SELECTED, INELIGIBLE, SUSPENDED, LATE_DATA
    score: Decimal | str | None
    target_weight: Decimal | str | None
    input_available_at: str | None  # ISO datetime of the input used
    orders: Sequence[OrderRecord] = field(default_factory=tuple)


def _iso(s: str) -> datetime:
    return datetime.fromisoformat(s)


class DecisionTrail:
    def __init__(self, run_id: str, config: Mapping[str, Any]) -> None:
        self.run_id = run_id
        self.config_hash = config_hash(config)
        self.entries: list[dict[str, Any]] = []

    def record(self, decision_at: str, decisions: Sequence[AssetDecision]) -> dict[str, Any]:
        d_at = _iso(decision_at)
        if self.entries and d_at <= _iso(self.entries[-1]["decision_at"]):
            raise TrailError("decision_at must be strictly increasing")
        rows = []
        for a in sorted(decisions, key=lambda x: x.asset):
            if a.input_available_at is not None and _iso(a.input_available_at) > d_at:
                raise TrailError(f"{a.asset}: available_at after decision_at (look-ahead)")
            orders = []
            for o in a.orders:
                if datetime.fromisoformat(o.planned_fill_date).date() <= d_at.date():
                    raise TrailError(f"{a.asset}: fill not after decision date (next-open)")
                orders.append({"asset": o.asset, "side": o.side,
                               "quantity": _dec(o.quantity),
                               "planned_fill_date": o.planned_fill_date})
            rows.append({"asset": a.asset, "eligible": a.eligible, "reason": a.reason,
                         "score": _dec(a.score), "target_weight": _dec(a.target_weight),
                         "input_available_at": a.input_available_at, "orders": orders})
        body = {"schema": SCHEMA_VERSION, "run_id": self.run_id,
                "config_hash": self.config_hash, "decision_at": decision_at,
                "seq": len(self.entries), "assets": rows}
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        entry = {**body, "prev_hash": prev,
                 "hash": hashlib.sha256((prev + _canon(body)).encode()).hexdigest()}
        self.entries.append(entry)
        return entry

    def to_jsonl(self) -> str:
        return "".join(_canon(e) + "\n" for e in self.entries)


def verify_jsonl(text: str, expected_config_hash: str | None = None) -> int:
    """Replay the chain; raise TrailError on any tampering. Returns entry count."""
    prev, last_at, n = GENESIS, None, 0
    for line in text.splitlines():
        e = json.loads(line)
        body = {k: v for k, v in e.items() if k not in ("hash", "prev_hash")}
        if e.get("prev_hash") != prev:
            raise TrailError(f"entry {n}: broken chain")
        if e.get("hash") != hashlib.sha256((prev + _canon(body)).encode()).hexdigest():
            raise TrailError(f"entry {n}: hash mismatch")
        if body["seq"] != n:
            raise TrailError(f"entry {n}: bad sequence")
        if expected_config_hash and body["config_hash"] != expected_config_hash:
            raise TrailError(f"entry {n}: config hash differs")
        d_at = _iso(body["decision_at"])
        if last_at is not None and d_at <= last_at:
            raise TrailError(f"entry {n}: decision_at not increasing")
        for a in body["assets"]:
            if a["input_available_at"] and _iso(a["input_available_at"]) > d_at:
                raise TrailError(f"entry {n}: future available_at")
            for o in a["orders"]:
                if datetime.fromisoformat(o["planned_fill_date"]).date() <= d_at.date():
                    raise TrailError(f"entry {n}: fill not after decision")
        prev, last_at, n = e["hash"], d_at, n + 1
    return n
