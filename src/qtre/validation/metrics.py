"""Performance metrics over a complete, aligned NAV series.

Hypothesis/baseline: none; this module only describes a series. Units: NAV in
BRL (Decimal); returns are simple total returns per observation interval.
Exact quantities (returns, drawdown) use Decimal. Annualized analytics
(volatility, Sharpe, CAGR) use float: they involve sqrt/pow, inputs are
finite-checked, and results are descriptive only (no significance claim).
"""

from datetime import date
from decimal import Decimal
from math import isfinite, sqrt


class MetricsError(ValueError):
    """Raised when a series cannot support the requested metric."""


def _navs(nav) -> list[Decimal]:
    values = []
    for value in nav:
        if value is None:
            raise MetricsError("NAV_INCOMPLETO: missing NAV mark")
        number = value if isinstance(value, Decimal) else Decimal(str(value))
        if not number.is_finite() or number <= 0:
            raise MetricsError("NAV must be finite and positive")
        values.append(number)
    if len(values) < 2:
        raise MetricsError("at least two NAV marks are required")
    return values


def period_returns(nav) -> list[Decimal]:
    """Simple return of each interval: nav[i] / nav[i-1] - 1."""
    values = _navs(nav)
    return [b / a - 1 for a, b in zip(values, values[1:])]


def cumulative_return(nav) -> Decimal:
    """Simple cumulative return from the first to the last NAV mark."""
    values = _navs(nav)
    return values[-1] / values[0] - 1


def max_drawdown(nav) -> dict:
    """Largest peak-to-trough loss (<= 0) and its duration in observations.

    `duration` counts observations from the peak to the trough of the worst
    drawdown; `longest_underwater` is the longest run of observations spent
    below a prior peak (until a new high is made or the series ends).
    """
    values = _navs(nav)
    peak, peak_i = values[0], 0
    worst, worst_peak_i, worst_trough_i = Decimal(0), 0, 0
    longest = current = 0
    for i, value in enumerate(values):
        if value >= peak:
            peak, peak_i, current = value, i, 0
        else:
            current += 1
            longest = max(longest, current)
            depth = value / peak - 1
            if depth < worst:
                worst, worst_peak_i, worst_trough_i = depth, peak_i, i
    return {"max_drawdown": worst, "peak_index": worst_peak_i,
            "trough_index": worst_trough_i, "duration": worst_trough_i - worst_peak_i,
            "longest_underwater": longest}


def drawdown_series(nav) -> list[Decimal]:
    """Drawdown (value / running peak - 1) at each NAV mark."""
    values = _navs(nav)
    peak, out = values[0], []
    for value in values:
        peak = max(peak, value)
        out.append(value / peak - 1)
    return out


def _finite(name: str, value) -> float:
    number = float(value)
    if not isfinite(number):
        raise MetricsError(f"{name} must be finite")
    return number


def annualized_volatility(nav, periods_per_year: int) -> float:
    """Sample (n-1) standard deviation of period returns times sqrt(periods)."""
    if periods_per_year <= 0:
        raise MetricsError("periods_per_year must be positive")
    rets = [float(r) for r in period_returns(nav)]
    if len(rets) < 2:
        raise MetricsError("at least two returns are required for volatility")
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return sqrt(var) * sqrt(periods_per_year)


def annualized_return(nav, periods_per_year: int) -> float:
    """Geometric (CAGR-style) annualization over the observed intervals."""
    if periods_per_year <= 0:
        raise MetricsError("periods_per_year must be positive")
    values = _navs(nav)
    growth = _finite("growth", values[-1] / values[0])
    years = (len(values) - 1) / periods_per_year
    return growth ** (1 / years) - 1


def sharpe_ratio(nav, periods_per_year: int, risk_free_annual) -> float:
    """Mean excess period return / sample std, annualized by sqrt(periods).

    The annual risk-free rate (simple fraction, e.g. 0.10) is required and is
    converted to a per-period rate geometrically. Zero-volatility series are
    rejected rather than returning an infinite ratio.
    """
    if periods_per_year <= 0:
        raise MetricsError("periods_per_year must be positive")
    rf_annual = _finite("risk_free_annual", risk_free_annual)
    if rf_annual <= -1:
        raise MetricsError("risk_free_annual must be > -1")
    rf = (1 + rf_annual) ** (1 / periods_per_year) - 1
    excess = [float(r) - rf for r in period_returns(nav)]
    if len(excess) < 2:
        raise MetricsError("at least two returns are required for Sharpe")
    mean = sum(excess) / len(excess)
    var = sum((r - mean) ** 2 for r in excess) / (len(excess) - 1)
    if var <= 0 or not isfinite(var):
        raise MetricsError("Sharpe undefined: zero or non-finite volatility")
    return mean / sqrt(var) * sqrt(periods_per_year)


def describe_nav(nav_rows, periods_per_year: int, risk_free_annual) -> dict:
    """Metrics from persisted nav rows; refuses any incomplete mark.

    Never imputes zero returns: one non-COMPLETE row makes every metric
    unavailable (status NAV_INCOMPLETO).
    """
    rows = list(nav_rows)
    if any(row.get("status") != "COMPLETE" or row.get("nav_brl") is None for row in rows):
        return {"status": "NAV_INCOMPLETO", "observations": len(rows)}
    nav = [Decimal(str(row["nav_brl"])) for row in rows]
    result = {"status": "AVAILABLE_SYNTHETIC", "observations": len(nav),
              "periods_per_year": periods_per_year, "risk_free_annual": risk_free_annual,
              "cumulative_return": cumulative_return(nav),
              "drawdown": max_drawdown(nav)}
    result["exposure"] = exposure(rows)
    if risk_free_annual is None:
        result["sharpe"], result["sharpe_reason"] = None, "risk_free_annual not provided"
    for key, fn in (("annualized_return", lambda: annualized_return(nav, periods_per_year)),
                    ("annualized_volatility", lambda: annualized_volatility(nav, periods_per_year)),
                    ("sharpe", lambda: sharpe_ratio(nav, periods_per_year, risk_free_annual))):
        if key == "sharpe" and risk_free_annual is None:
            continue
        try:
            result[key] = fn()
        except MetricsError as error:
            result[key] = None
            result[f"{key}_reason"] = str(error)
    return result


def turnover(fills, nav) -> Decimal:
    """One-sided turnover: sum|notional| / (2 x mean NAV), per the F2 protocol."""
    values = _navs(nav)
    traded = sum((abs(Decimal(str(f["notional_brl"]))) for f in fills), Decimal(0))
    return traded / (2 * (sum(values, Decimal(0)) / len(values)))


def exposure(nav_rows) -> dict:
    """Per-session long exposure, cash and receivable weights over NAV.

    The engine is long-only, so gross == net == positions_value / NAV.
    Requires every row COMPLETE; never imputes missing marks.
    """
    rows = list(nav_rows)
    if not rows or any(r.get("status") != "COMPLETE" or r.get("nav_brl") is None for r in rows):
        raise MetricsError("NAV_INCOMPLETO: exposure needs complete marks")
    long_w, cash_w = [], []
    for r in rows:
        nav = Decimal(str(r["nav_brl"]))
        if nav <= 0:
            raise MetricsError("NAV must be positive")
        long_w.append(Decimal(str(r["positions_value_brl"])) / nav)
        cash_w.append(Decimal(str(r["cash_brl"])) / nav)
    n = len(rows)
    return {"gross_mean": sum(long_w, Decimal(0)) / n, "gross_max": max(long_w),
            "net_mean": sum(long_w, Decimal(0)) / n, "net_max": max(long_w),
            "cash_mean": sum(cash_w, Decimal(0)) / n, "cash_min": min(cash_w)}
