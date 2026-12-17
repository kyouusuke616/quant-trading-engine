"""Overfitting and sample-size diagnostics: PBO (CSCV), MinTRL and White's Reality Check.

Informative only: nothing here changes DSR, the v1 verdict or any trading logic, and the v2
verdict criteria (gate G2) are not approved. Synthetic inputs must be labelled
`INCONCLUSIVO_SINTETICO` by the caller (`overfitting_report`).

Conventions: per-period simple returns as floats (ranking statistics and ratios, no money
accounting; Decimal accounting is untouched). Sharpe is per period (mean / sample stdev, ddof=1,
zero risk-free unless the caller subtracts it); annualisation happens only in presentation with an
explicit `periods_per_year`. Non-finite input is rejected. Rows are periods, columns are the N
registered attempts, all on one aligned, complete calendar.

Definitions implemented (not visually re-checked against the original pages: sources unavailable
in this environment; see docs/contrato-overfitting-v1.md):
- PBO: Bailey, Borwein, Lopez de Prado & Zhu (2017), combinatorially symmetric cross-validation.
- MinTRL: Bailey & Lopez de Prado (2012), "The Sharpe Ratio Efficient Frontier".
- Reality Check: White (2000), with the repo's circular moving-block bootstrap (seed required).
"""

from itertools import combinations
from math import ceil, comb, isfinite, log, sqrt
import random
from statistics import NormalDist

from qtre.validation.inference import InferenceError, return_moments, sharpe_stat

_NORMAL = NormalDist()
SYNTHETIC_LABEL = "INCONCLUSIVO_SINTETICO"


def _matrix(rows, *, min_rows: int, min_cols: int) -> list[list[float]]:
    data = [[float(v) for v in row] for row in rows]
    if len(data) < min_rows:
        raise InferenceError(f"at least {min_rows} rows (periods) required")
    width = len(data[0])
    if width < min_cols or any(len(row) != width for row in data):
        raise InferenceError(f"matrix must be rectangular with at least {min_cols} columns")
    if not all(isfinite(v) for row in data for v in row):
        raise InferenceError("non-finite value in matrix")
    return data


def probability_of_backtest_overfitting(returns_matrix, *, blocks: int = 8,
                                        max_combinations: int = 20000) -> dict:
    """PBO via CSCV over a T x N per-period return matrix.

    The S blocks are contiguous; every choice of S/2 blocks is the in-sample set once and its
    complement the out-of-sample set. For each choice the in-sample best column (per-period Sharpe)
    is ranked out of sample (mid-rank for ties, omega = rank / (N + 1)); lambda = ln(omega/(1-omega));
    PBO is the share of choices with lambda <= 0. Ties for the in-sample best split their weight
    equally, so the result is invariant to column permutation. A zero-variance selection makes the
    Sharpe undefined and is rejected, never silently scored.
    """
    s = blocks
    data = _matrix(returns_matrix, min_rows=4, min_cols=2)
    t, n = len(data), len(data[0])
    if s < 2 or s % 2:
        raise InferenceError("blocks must be an even integer >= 2")
    if t % s or t // s < 2:
        raise InferenceError("rows must be divisible by blocks with at least 2 rows per block")
    total = comb(s, s // 2)
    if total > max_combinations:
        raise InferenceError(f"{total} combinations exceed max_combinations={max_combinations}")
    size = t // s
    columns = [[data[i][j] for i in range(t)] for j in range(n)]

    def sharpes(chosen):
        return [sharpe_stat([col[b * size + k] for b in chosen for k in range(size)]) for col in columns]

    logits, weights = [], []
    for ins in combinations(range(s), s // 2):
        out = tuple(b for b in range(s) if b not in ins)
        sr_in, sr_out = sharpes(ins), sharpes(out)
        best = max(sr_in)
        winners = [j for j in range(n) if sr_in[j] == best]
        for j in winners:
            below = sum(v < sr_out[j] for v in sr_out)
            equal = sum(v == sr_out[j] for v in sr_out)
            rank = below + (equal + 1) / 2  # mid-rank in 1..N
            omega = rank / (n + 1)
            logits.append(log(omega / (1 - omega)))
            weights.append(1 / len(winners))
    pbo = sum(w for lam, w in zip(logits, weights) if lam <= 0) / total
    ordered = sorted(zip(logits, weights))
    return {"pbo": pbo, "n_combinations": total, "n_attempts": n, "n_periods": t, "blocks": s,
            "logit_mean": sum(lam * w for lam, w in zip(logits, weights)) / total,
            "logits_sorted": [lam for lam, _ in ordered]}


def min_track_record_length(sharpe: float, *, skew: float = 0.0, kurtosis: float = 3.0,
                            benchmark_sharpe: float = 0.0, confidence: float = 0.95,
                            periods_per_year: int | None = None) -> dict:
    """Minimum number of periods for Sharpe to exceed `benchmark_sharpe` at `confidence`.

    MinTRL = 1 + [1 - skew*SR + (kurtosis-1)/4 * SR^2] * (z / (SR - SR*))^2, Sharpe per period,
    kurtosis raw (normal = 3). Assumes stationary, serially independent returns. Sharpe at or
    below the benchmark has no finite answer and is rejected.
    """
    for name, value in (("sharpe", sharpe), ("skew", skew), ("kurtosis", kurtosis),
                        ("benchmark_sharpe", benchmark_sharpe)):
        if not isfinite(float(value)):
            raise InferenceError(f"{name} must be finite")
    if not 0.5 < confidence < 1:
        raise InferenceError("confidence must be in (0.5, 1)")
    if sharpe <= benchmark_sharpe:
        raise InferenceError("Sharpe does not exceed the benchmark: MinTRL is undefined")
    radicand = 1 - skew * sharpe + (kurtosis - 1) / 4 * sharpe ** 2
    if radicand <= 0:
        raise InferenceError("Sharpe variance estimator is non-positive")
    z = _NORMAL.inv_cdf(confidence)
    value = 1 + radicand * (z / (sharpe - benchmark_sharpe)) ** 2
    out = {"min_trl": value, "min_trl_periods": ceil(value), "confidence": confidence,
           "sharpe_per_period": sharpe, "benchmark_sharpe": benchmark_sharpe}
    if periods_per_year is not None:
        if periods_per_year < 1:
            raise InferenceError("periods_per_year must be >= 1")
        out["min_trl_years"] = value / periods_per_year
        out["periods_per_year"] = periods_per_year
    return out


def sample_sufficiency(returns, *, benchmark_sharpe: float = 0.0, confidence: float = 0.95,
                       periods_per_year: int | None = None) -> dict:
    """MinTRL from the sample's own Sharpe, skewness and kurtosis, versus its length."""
    moments = return_moments(returns)
    result = min_track_record_length(moments["sharpe"], skew=moments["skew"],
                                     kurtosis=moments["kurtosis"], benchmark_sharpe=benchmark_sharpe,
                                     confidence=confidence, periods_per_year=periods_per_year)
    result.update(n_obs=moments["n_obs"], sufficient=moments["n_obs"] >= result["min_trl"])
    return result


def reality_check(differentials, *, seed: int, block_length: int | None = None,
                  n_resamples: int = 1000) -> dict:
    """White (2000) Reality Check on a T x K matrix of performance differentials versus the baseline.

    V = max_k sqrt(T) * mean(d_k); the null distribution recentres each column at its sample mean and
    resamples whole rows with a seeded circular moving-block bootstrap, so cross-attempt dependence is
    kept. p = share of resamples with V* >= V (resolution 1/n_resamples; p = 0 means below that).
    Valid only for weak dependence and block length << T; a short sample is not corrected, and
    attempts missing from the matrix invalidate the reading.
    """
    data = _matrix(differentials, min_rows=3, min_cols=1)
    t, k = len(data), len(data[0])
    block = block_length if block_length is not None else max(1, ceil(t ** (1 / 3)))
    if not 1 <= block <= t:
        raise InferenceError("block_length must be in [1, T]")
    if n_resamples < 100:
        raise InferenceError("n_resamples must be >= 100")
    means = [sum(data[i][j] for i in range(t)) / t for j in range(k)]
    stat = max(sqrt(t) * m for m in means)
    rng = random.Random(seed)
    exceed = 0
    for _ in range(n_resamples):
        idx: list[int] = []
        while len(idx) < t:
            start = rng.randrange(t)
            idx.extend((start + off) % t for off in range(block))
        idx = idx[:t]
        boot = max(sqrt(t) * (sum(data[i][j] for i in idx) / t - means[j]) for j in range(k))
        exceed += boot >= stat
    return {"statistic": stat, "p_value": exceed / n_resamples, "best_attempt": means.index(max(means)),
            "n_attempts": k, "n_periods": t, "block_length": block, "n_resamples": n_resamples,
            "seed": seed}


def overfitting_report(returns_matrix, *, baseline_index: int, seed: int, synthetic: bool,
                       blocks: int = 8, periods_per_year: int | None = None) -> dict:
    """Informative bundle; `synthetic=True` stamps every output INCONCLUSIVO_SINTETICO."""
    data = _matrix(returns_matrix, min_rows=4, min_cols=2)
    n = len(data[0])
    if not 0 <= baseline_index < n:
        raise InferenceError("baseline_index out of range")
    others = [j for j in range(n) if j != baseline_index]
    diffs = [[row[j] - row[baseline_index] for j in others] for row in data]
    report = {"status": SYNTHETIC_LABEL if synthetic else "INFORMATIVO",
              "n_attempts": n, "n_periods": len(data), "informative_only": True,
              "pbo": probability_of_backtest_overfitting(data, blocks=blocks),
              "reality_check": reality_check(diffs, seed=seed),
              "assumptions": ["stationary returns", "weak serial dependence (block bootstrap)",
                              "all attempts registered", "complete aligned calendar"]}
    best = max(range(n), key=lambda j: sharpe_stat([row[j] for row in data]))
    column = [row[best] for row in data]
    try:
        report["sample_sufficiency"] = sample_sufficiency(column, periods_per_year=periods_per_year)
    except InferenceError as exc:
        report["sample_sufficiency"] = {"undefined": str(exc)}
    return report
