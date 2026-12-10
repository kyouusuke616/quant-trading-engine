"""Robustness tools: attempt registry, DSR, block bootstrap, sensitivity map.

Hypothesis/baseline: none. These are descriptive/inferential *mechanics*; with
synthetic data they establish no statistical significance. Analytics use float
(they need inverse-normal, sqrt and resampling); every input is finite-checked.
Accounting stays in Decimal elsewhere and is not touched here.

Units: Sharpe ratios passed to PSR/DSR are **per-period, not annualized**, and
`n_obs` is the number of return observations behind them. Kurtosis is the raw
(non-excess) kurtosis, so a Gaussian has 3.

Formulas follow Bailey & Lopez de Prado (2012/2014) as recalled by the author;
they were NOT checked against the original PDF pages (see docs/robustez-f2-v1.md).
"""

from __future__ import annotations

import hashlib
import json
from math import e, isfinite, sqrt
from random import Random
from statistics import NormalDist

_NORMAL = NormalDist()
EULER_GAMMA = 0.5772156649015329


class RobustnessError(ValueError):
    """Raised when an input cannot support the requested analysis."""


def _finite(name: str, value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise RobustnessError(f"{name} must be numeric") from None
    if not isfinite(number):
        raise RobustnessError(f"{name} must be finite")
    return number


def _series(name: str, values, minimum: int) -> list[float]:
    out = []
    for value in values:
        if value is None:
            raise RobustnessError(f"{name}: missing observation (no imputation)")
        out.append(_finite(name, value))
    if len(out) < minimum:
        raise RobustnessError(f"{name}: at least {minimum} observations required")
    return out


# --------------------------------------------------------------------------
# Attempt registry (N for the DSR)
# --------------------------------------------------------------------------

class AttemptRegistry:
    """Append-only record of every selection attempt, including failed ones.

    `n_trials` counts distinct configurations; an identical repetition is kept
    in the log (so it is auditable) but not counted twice. Changing hypothesis
    or configuration is a new attempt and never overwrites an earlier one.
    """

    STATUSES = ("COMPLETED", "FAILED", "DISCARDED")

    def __init__(self) -> None:
        self._rows: list[dict] = []

    @staticmethod
    def _key(hypothesis: str, strategy_id: str, params: dict) -> str:
        blob = json.dumps({"h": hypothesis, "s": strategy_id, "p": params},
                          sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(blob.encode()).hexdigest()

    def record(self, *, hypothesis: str, strategy_id: str, params: dict,
               status: str, sharpe: float | None = None, seed: int | None = None,
               seed_reason: str | None = None) -> dict:
        if status not in self.STATUSES:
            raise RobustnessError(f"status must be one of {self.STATUSES}")
        if not hypothesis or not strategy_id:
            raise RobustnessError("hypothesis and strategy_id are required")
        if seed is None and not seed_reason:
            raise RobustnessError("seed is null: a reason is required")
        if sharpe is not None:
            sharpe = _finite("sharpe", sharpe)
        key = self._key(hypothesis, strategy_id, params)
        row = {"attempt": len(self._rows), "config_key": key,
               "hypothesis": hypothesis, "strategy_id": strategy_id,
               "params": dict(params), "status": status, "sharpe": sharpe,
               "seed": seed, "seed_reason": seed_reason,
               "repeat_of": next((r["attempt"] for r in self._rows
                                  if r["config_key"] == key), None)}
        self._rows.append(row)
        return dict(row)

    @property
    def rows(self) -> list[dict]:
        return [dict(r) for r in self._rows]

    def n_trials(self) -> int:
        return len({r["config_key"] for r in self._rows})

    def trial_sharpes(self) -> list[float]:
        """Sharpe of the first completed run of each distinct configuration."""
        seen, out = set(), []
        for r in self._rows:
            if r["config_key"] in seen or r["sharpe"] is None:
                continue
            seen.add(r["config_key"])
            out.append(r["sharpe"])
        return out

    def to_json(self) -> str:
        return json.dumps(self._rows, sort_keys=True, separators=(",", ":"))

    def digest(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()


# --------------------------------------------------------------------------
# Sharpe statistics
# --------------------------------------------------------------------------

def sample_moments(returns) -> dict:
    """Per-period mean, sample std, Sharpe (rf=0), skewness, raw kurtosis."""
    r = _series("returns", returns, 4)
    n = len(r)
    mean = sum(r) / n
    var = sum((x - mean) ** 2 for x in r) / (n - 1)
    if var <= 0:
        raise RobustnessError("zero variance: Sharpe undefined")
    sd = sqrt(var)
    m2 = sum((x - mean) ** 2 for x in r) / n
    m3 = sum((x - mean) ** 3 for x in r) / n
    m4 = sum((x - mean) ** 4 for x in r) / n
    return {"n_obs": n, "mean": mean, "std": sd, "sharpe": mean / sd,
            "skewness": m3 / m2 ** 1.5, "kurtosis": m4 / m2 ** 2}


def probabilistic_sharpe_ratio(sharpe: float, benchmark_sharpe: float, n_obs: int,
                               skewness: float = 0.0, kurtosis: float = 3.0) -> float:
    """P(true SR > benchmark) given an observed per-period SR (Bailey-LdP)."""
    sr = _finite("sharpe", sharpe)
    sr0 = _finite("benchmark_sharpe", benchmark_sharpe)
    skew = _finite("skewness", skewness)
    kurt = _finite("kurtosis", kurtosis)
    if int(n_obs) != n_obs or n_obs < 2:
        raise RobustnessError("n_obs must be an integer >= 2")
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    if denom <= 0:
        raise RobustnessError("PSR undefined: non-positive variance term")
    return _NORMAL.cdf((sr - sr0) * sqrt(n_obs - 1) / sqrt(denom))


def expected_max_sharpe(n_trials: int, trial_sharpe_variance: float) -> float:
    """Expected maximum SR among `n_trials` unskilled trials (the DSR benchmark)."""
    if int(n_trials) != n_trials or n_trials < 1:
        raise RobustnessError("n_trials must be an integer >= 1")
    var = _finite("trial_sharpe_variance", trial_sharpe_variance)
    if var < 0:
        raise RobustnessError("trial_sharpe_variance must be >= 0")
    if n_trials == 1:
        return 0.0
    return sqrt(var) * ((1 - EULER_GAMMA) * _NORMAL.inv_cdf(1 - 1 / n_trials)
                        + EULER_GAMMA * _NORMAL.inv_cdf(1 - 1 / (n_trials * e)))


def deflated_sharpe_ratio(returns, registry: AttemptRegistry) -> dict:
    """DSR of `returns` with N and the trial-SR variance taken from `registry`.

    With N == 1 there is no selection to deflate and the benchmark is 0.
    With N > 1 at least two trial Sharpes are required for their variance.
    """
    m = sample_moments(returns)
    n = registry.n_trials()
    if n < 1:
        raise RobustnessError("registry has no attempts: N is unknown")
    sharpes = registry.trial_sharpes()
    if n > 1:
        if len(sharpes) < 2:
            raise RobustnessError("need >= 2 trial Sharpes to estimate their variance")
        mu = sum(sharpes) / len(sharpes)
        variance = sum((s - mu) ** 2 for s in sharpes) / (len(sharpes) - 1)
    else:
        variance = 0.0
    sr0 = expected_max_sharpe(n, variance)
    dsr = probabilistic_sharpe_ratio(m["sharpe"], sr0, m["n_obs"],
                                     m["skewness"], m["kurtosis"])
    return {"dsr": dsr, "sharpe": m["sharpe"], "benchmark_sharpe": sr0,
            "n_trials": n, "trial_sharpe_variance": variance,
            "n_obs": m["n_obs"], "skewness": m["skewness"], "kurtosis": m["kurtosis"],
            "registry_digest": registry.digest()}


# --------------------------------------------------------------------------
# Moving-block bootstrap
# --------------------------------------------------------------------------

def block_bootstrap_ci(values, statistic, *, block_length: int, n_resamples: int,
                       seed: int, confidence: float = 0.95) -> dict:
    """Percentile CI from a moving-block bootstrap (blocks stay contiguous).

    Block length must be chosen by the caller and reflects an assumption about
    serial dependence; it is reported, not tuned here. Non-circular blocks:
    start positions are 0..n-block_length. The seed is recorded in the result.
    """
    data = _series("values", values, 2)
    n = len(data)
    if int(block_length) != block_length or not 1 <= block_length <= n:
        raise RobustnessError("block_length must be an integer in [1, n]")
    if int(n_resamples) != n_resamples or n_resamples < 1:
        raise RobustnessError("n_resamples must be an integer >= 1")
    if not 0 < confidence < 1:
        raise RobustnessError("confidence must be in (0, 1)")
    rng = Random(seed)
    starts = n - block_length + 1
    stats = []
    for _ in range(n_resamples):
        sample: list[float] = []
        while len(sample) < n:
            s = rng.randrange(starts)
            sample.extend(data[s:s + block_length])
        value = _finite("statistic", statistic(sample[:n]))
        stats.append(value)
    stats.sort()
    alpha = (1 - confidence) / 2
    lo = stats[int(alpha * (n_resamples - 1))]
    hi = stats[int((1 - alpha) * (n_resamples - 1))]
    return {"estimate": _finite("statistic", statistic(data)), "lower": lo, "upper": hi,
            "confidence": confidence, "block_length": block_length,
            "n_resamples": n_resamples, "seed": seed, "n_obs": n}


# --------------------------------------------------------------------------
# Parameter sensitivity map
# --------------------------------------------------------------------------

def sensitivity_map(grid: dict, *, tolerance: float = 0.25) -> dict:
    """Is the best point a region or an isolated spike?

    `grid` maps a tuple of ordered axis indices (ints) to a metric (higher is
    better). Neighbours differ by exactly 1 in one axis. A neighbour is
    "close" when metric >= best - tolerance * |best|. The best point is a
    REGIAO only when *every* existing neighbour is close; otherwise
    PONTO_ISOLADO. A best point with no neighbours is INCONCLUSIVO.
    `tolerance` must be registered before looking at results.
    """
    if not grid:
        raise RobustnessError("empty grid")
    tol = _finite("tolerance", tolerance)
    if tol < 0:
        raise RobustnessError("tolerance must be >= 0")
    cells = {tuple(k): _finite("metric", v) for k, v in grid.items()}
    dims = {len(k) for k in cells}
    if len(dims) != 1:
        raise RobustnessError("grid keys must share one dimensionality")
    best = max(cells, key=lambda k: (cells[k], tuple(-x for x in k)))
    neighbours = []
    for axis in range(len(best)):
        for step in (-1, 1):
            key = best[:axis] + (best[axis] + step,) + best[axis + 1:]
            if key in cells:
                neighbours.append(key)
    threshold = cells[best] - tol * abs(cells[best])
    close = [k for k in neighbours if cells[k] >= threshold]
    if not neighbours:
        label = "INCONCLUSIVO"
    elif len(close) == len(neighbours):
        label = "REGIAO"
    else:
        label = "PONTO_ISOLADO"
    return {"best": best, "best_metric": cells[best], "neighbours": sorted(neighbours),
            "close_neighbours": sorted(close), "threshold": threshold,
            "tolerance": tol, "label": label}


# --------------------------------------------------------------------------
# Verdict
# --------------------------------------------------------------------------

def strategy_verdict(*, dsr: float, ci_lower: float, sensitivity_label: str,
                     n_obs: int, min_obs: int, dsr_threshold: float = 0.95,
                     synthetic: bool = True) -> dict:
    """Numeric verdict with every threshold explicit and returned.

    SOBREVIVE requires all of: n_obs >= min_obs, DSR >= dsr_threshold, bootstrap
    CI lower bound > 0 and sensitivity REGIAO. Too few observations or an
    INCONCLUSIVO sensitivity gives INCONCLUSIVO; otherwise NAO_SOBREVIVE.
    `synthetic=True` caps the result at INCONCLUSIVO: synthetic data cannot
    establish significance.
    """
    d = _finite("dsr", dsr)
    lo = _finite("ci_lower", ci_lower)
    if sensitivity_label not in ("REGIAO", "PONTO_ISOLADO", "INCONCLUSIVO"):
        raise RobustnessError("unknown sensitivity label")
    checks = {"enough_obs": n_obs >= min_obs, "dsr": d >= dsr_threshold,
              "ci_lower_positive": lo > 0, "region": sensitivity_label == "REGIAO"}
    if synthetic:
        verdict, why = "INCONCLUSIVO", "synthetic data cannot establish significance"
    elif not checks["enough_obs"] or sensitivity_label == "INCONCLUSIVO":
        verdict, why = "INCONCLUSIVO", "insufficient sample or sensitivity"
    elif all(checks.values()):
        verdict, why = "SOBREVIVE", "all registered criteria met"
    else:
        verdict, why = "NAO_SOBREVIVE", "at least one registered criterion failed"
    return {"verdict": verdict, "reason": why, "checks": checks, "dsr": d,
            "ci_lower": lo, "n_obs": n_obs, "min_obs": min_obs,
            "dsr_threshold": dsr_threshold, "synthetic": synthetic}
