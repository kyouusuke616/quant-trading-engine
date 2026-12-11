"""Sampling inference over per-period returns: Deflated Sharpe and block bootstrap.

Hypothesis: none; descriptive/inferential tools only (no trading logic).
Units: per-period (non-annualized) simple returns; Sharpe is mean/stdev with
ddof=1 and a zero per-period risk-free rate unless the caller subtracts it.
Floats are used (sqrt, inverse normal CDF, resampling); inputs are finite-checked.
Dependence: the bootstrap is a circular moving-block bootstrap, valid only for
weak dependence with block length << n; it cannot fix short samples.
References: Bailey & Lopez de Prado (2014), "The Deflated Sharpe Ratio";
Politis & Romano (1992) circular block bootstrap.
"""

import random
from math import ceil, isfinite, sqrt
from statistics import NormalDist

EULER_GAMMA = 0.5772156649015329
_NORMAL = NormalDist()


class InferenceError(ValueError):
    """Raised when inputs cannot support the requested inference."""


def _series(values, minimum: int = 3) -> list[float]:
    out = [float(v) for v in values]
    if len(out) < minimum:
        raise InferenceError(f"at least {minimum} observations required")
    if not all(isfinite(v) for v in out):
        raise InferenceError("non-finite value in series")
    return out


def mean_stat(values: list[float]) -> float:
    """Arithmetic mean of a non-empty series."""
    return sum(values) / len(values)


def sharpe_stat(values: list[float]) -> float:
    """Per-period Sharpe (mean / sample stdev); undefined on zero variance."""
    mean = mean_stat(values)
    var = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    if var <= 0:
        raise InferenceError("zero variance: Sharpe undefined")
    return mean / sqrt(var)


def return_moments(returns) -> dict:
    """Sharpe, skewness and raw kurtosis (normal = 3) of per-period returns."""
    values = _series(returns)
    mean = mean_stat(values)
    m2 = sum((v - mean) ** 2 for v in values) / len(values)
    if m2 <= 0:
        raise InferenceError("zero variance: moments undefined")
    skew = sum((v - mean) ** 3 for v in values) / len(values) / m2 ** 1.5
    kurt = sum((v - mean) ** 4 for v in values) / len(values) / m2 ** 2
    return {"n_obs": len(values), "sharpe": sharpe_stat(values), "skew": skew, "kurtosis": kurt}


def expected_max_sharpe(trial_sharpes) -> float:
    """SR0: expected maximum Sharpe among N trials under the null of zero skill.

    N is the number of registered attempts (incl. the selected one); with
    N == 1 or no dispersion across trials the benchmark is 0.
    """
    sharpes = _series(trial_sharpes, minimum=1)
    n = len(sharpes)
    if n < 2:
        return 0.0
    mean = mean_stat(sharpes)
    var = sum((s - mean) ** 2 for s in sharpes) / (n - 1)
    if var <= 0:
        return 0.0
    return sqrt(var) * ((1 - EULER_GAMMA) * _NORMAL.inv_cdf(1 - 1 / n)
                        + EULER_GAMMA * _NORMAL.inv_cdf(1 - 1 / (n * 2.718281828459045)))


def deflated_sharpe_ratio(sharpe: float, n_obs: int, skew: float, kurtosis: float,
                          trial_sharpes) -> dict:
    """Probability that the true Sharpe exceeds SR0 given N trials and non-normality."""
    for name, value in (("sharpe", sharpe), ("skew", skew), ("kurtosis", kurtosis)):
        if not isfinite(float(value)):
            raise InferenceError(f"{name} must be finite")
    if n_obs < 3:
        raise InferenceError("n_obs must be >= 3")
    radicand = 1 - skew * sharpe + (kurtosis - 1) / 4 * sharpe ** 2
    if radicand <= 0:
        raise InferenceError("Sharpe variance estimator is non-positive")
    sr0 = expected_max_sharpe(trial_sharpes)
    z = (sharpe - sr0) * sqrt(n_obs - 1) / sqrt(radicand)
    return {"dsr": _NORMAL.cdf(z), "sr0": sr0, "z": z, "n_trials": len(list(trial_sharpes)),
            "n_obs": n_obs}


def block_bootstrap_ci(returns, statistic=sharpe_stat, *, seed: int, block_length: int | None = None,
                       n_resamples: int = 2000, confidence: float = 0.95) -> dict:
    """Percentile CI of `statistic` under a seeded circular moving-block bootstrap."""
    values = _series(returns)
    n = len(values)
    block = block_length if block_length is not None else max(1, ceil(n ** (1 / 3)))
    if not 1 <= block <= n:
        raise InferenceError("block_length must be in [1, n]")
    if n_resamples < 100 or not 0 < confidence < 1:
        raise InferenceError("need n_resamples >= 100 and 0 < confidence < 1")
    rng = random.Random(seed)
    stats = []
    for _ in range(n_resamples):
        sample: list[float] = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(values[(start + k) % n] for k in range(block))
        stats.append(statistic(sample[:n]))
    stats.sort()
    tail = (1 - confidence) / 2
    low = stats[int(tail * n_resamples)]
    high = stats[min(n_resamples - 1, int((1 - tail) * n_resamples))]
    return {"estimate": statistic(values), "low": low, "high": high, "confidence": confidence,
            "block_length": block, "n_resamples": n_resamples, "seed": seed, "n_obs": n}
