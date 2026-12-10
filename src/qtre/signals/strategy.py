"""Typed strategy interface and classic strategies sharing the Signal contract."""

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from decimal import Context, Decimal, localcontext
from statistics import fmean, pstdev
from typing import Protocol, runtime_checkable

from qtre.calendar import formation_sessions
from qtre.data.snapshot import Snapshot
from qtre.signals import Signal, momentum_12_2
from qtre.universe import listed_members


@runtime_checkable
class Strategy(Protocol):
    strategy_id: str

    def generate_signal(self, snapshot: Snapshot, *, decision_at: datetime,
                        formation_session: str | None = None) -> tuple[Signal, ...]:
        """Return one Signal per listed instrument using only data available at decision_at."""


@dataclass(frozen=True)
class Momentum12_2:
    strategy_id: str = "momentum_12_2"

    def generate_signal(self, snapshot: Snapshot, *, decision_at: datetime,
                        formation_session: str | None = None) -> tuple[Signal, ...]:
        return momentum_12_2(snapshot, decision_at=decision_at, formation_session=formation_session)


@dataclass(frozen=True)
class MeanReversionZScore:
    """Score = -(close - SMA) / population std over the last `window` daily closes.

    Higher score means more oversold. No liquidity/price filters are applied
    here (hypothesis in docs/preregistro-reversao-media-v1.md); a flat window
    (zero std) is ineligible rather than scored.
    """
    window: int = 20
    strategy_id: str = "mean_reversion_zscore"

    def __post_init__(self) -> None:
        if self.window < 5:
            raise ValueError("window must be at least 5 sessions")

    def generate_signal(self, snapshot: Snapshot, *, decision_at: datetime,
                        formation_session: str | None = None) -> tuple[Signal, ...]:
        with localcontext(Context(prec=28)):
            past = formation_sessions(snapshot, decision_at, formation_session)
            formation = past[-1]["session"]
            days = [r["session"] for r in past[-self.window:]]
            bars = {(r["instrument_id"], r["session"]): r
                    for r in snapshot.available("bars", decision_at)}
            results = []
            for instrument in listed_members(snapshot, formation, as_of=decision_at):
                rows = [bars.get((instrument, d)) for d in days]
                used = [r for r in rows if r is not None]
                latest = max((datetime.fromisoformat(r["available_at"].replace("Z", "+00:00"))
                              for r in used), default=None)
                keys = tuple(sorted(f"bar:{instrument}:{r['session']}" for r in used))
                score, reason = None, "ok"
                if len(past) < self.window or len(used) < self.window:
                    reason = "missing_window_close"
                else:
                    closes = [Decimal(str(r["close"])) for r in rows]
                    mean, std = fmean(map(float, closes)), pstdev(map(float, closes))
                    if std == 0.0:
                        reason = "zero_variance"
                    else:
                        score = -(closes[-1] - Decimal(repr(mean))) / Decimal(repr(std))
                results.append(Signal(instrument, decision_at, formation, latest, score,
                                      score is not None, reason, keys))
            return tuple(sorted(results, key=lambda s: s.instrument_id))


DEFAULT_STRATEGY_ID = Momentum12_2.strategy_id


def strategy_manifest(strategy: Strategy) -> dict:
    """Identity and parameters recorded in run manifests (JSON-serialisable).

    Parameters come from an optional ``params`` mapping on the strategy, else from
    dataclass fields; a plain class without either records empty parameters.
    """
    declared = getattr(strategy, "params", None)
    if declared is not None:
        params = dict(declared)
    elif is_dataclass(strategy):
        params = {f.name: getattr(strategy, f.name) for f in fields(strategy) if f.name != "strategy_id"}
    else:
        params = {}
    return {"strategy_id": strategy.strategy_id, "params": params}


def exposure_scale(strategy: Strategy | None, snapshot: Snapshot, *, decision_at: datetime,
                   formation_session: str, selected: tuple[Signal, ...]) -> Decimal:
    """Fraction of NAV to invest (0 < scale <= 1); 1 unless the strategy defines `exposure_scale`."""
    method = getattr(strategy, "exposure_scale", None)
    if method is None:
        return Decimal(1)
    scale = method(snapshot, decision_at=decision_at, formation_session=formation_session,
                   selected=tuple(selected))
    if not isinstance(scale, Decimal) or not Decimal(0) < scale <= Decimal(1):
        raise ValueError("exposure_scale must be a Decimal in (0, 1]")
    return scale
