"""EWMA volatility signal (low-volatility ranking) and risk-target exposure.

Pre-registration: docs/preregistro-volatilidade-ewma-v1.md. Floats are used for
the recursion and sqrt; inputs come from Decimal closes and are finite-checked.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Context, Decimal, localcontext
from math import isfinite, sqrt

from qtre.calendar import formation_sessions
from qtre.data.snapshot import Snapshot
from qtre.signals import Signal
from qtre.universe import listed_members


def ewma_volatility(returns, lam: float = 0.94) -> float:
    """Zero-mean EWMA volatility: s2_1 = r_1^2; s2_t = lam*s2_{t-1} + (1-lam)*r_t^2."""
    values = [float(r) for r in returns]
    if not values or not all(isfinite(v) for v in values):
        raise ValueError("returns must be non-empty and finite")
    if not 0 < lam < 1:
        raise ValueError("lam must be in (0, 1)")
    variance = values[0] ** 2
    for r in values[1:]:
        variance = lam * variance + (1 - lam) * r * r
    return sqrt(variance)


def vol_target_exposure(daily_vol: float, target_annual: float, cap: float = 1.0,
                        periods_per_year: int = 252) -> float:
    """Fraction invested to reach the annual volatility target, capped (no leverage by default)."""
    if not (isfinite(daily_vol) and daily_vol > 0 and target_annual > 0 and cap > 0):
        raise ValueError("daily_vol, target_annual and cap must be finite and positive")
    return min(cap, target_annual / (daily_vol * sqrt(periods_per_year)))


@dataclass(frozen=True)
class EwmaLowVolatility:
    """Score = -EWMA daily volatility over the last `window` closes (lower vol ranks higher)."""
    window: int = 60
    lam: float = 0.94
    strategy_id: str = "ewma_low_volatility"

    def __post_init__(self) -> None:
        if self.window < 5:
            raise ValueError("window must be at least 5 sessions")
        if not 0 < self.lam < 1:
            raise ValueError("lam must be in (0, 1)")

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
                    closes = [float(r["close"]) for r in rows]
                    sigma = ewma_volatility([b / a - 1 for a, b in zip(closes, closes[1:])], self.lam)
                    if sigma == 0.0:
                        reason = "zero_variance"
                    else:
                        score = -Decimal(repr(sigma))
                results.append(Signal(instrument, decision_at, formation, latest, score,
                                      score is not None, reason, keys))
            return tuple(sorted(results, key=lambda s: s.instrument_id))
