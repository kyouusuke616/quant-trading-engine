"""Walk-forward mechanics: chronological folds, train-only selection, one stitched OOS curve.

Hypothesis/baseline: none; this module only provides the splitting/selection
procedure. Inputs: aligned, complete per-period simple returns (Decimal) for
each candidate (strategy/parameter set). Units: returns per observation.
Timing: fold k trains on [train_start, train_end), skips `embargo` observations
(purge of overlapping information), then tests on the next `test_size`
observations. The final `holdout` observations are never read.
Selection uses only the training window; ties break by candidate id.
Every (candidate, fold) selection evaluation is counted in `attempts` (N for
later multiple-testing work). Results are descriptive: no significance claim.
"""

from dataclasses import dataclass
from decimal import Decimal


class WalkForwardError(ValueError):
    """Raised when the folds or inputs cannot support a valid walk-forward."""


@dataclass(frozen=True)
class Fold:
    """One walk-forward fold with half-open train and test index ranges."""
    index: int
    train: tuple[int, int]  # [start, end)
    test: tuple[int, int]   # [start, end)


def walk_forward_folds(n: int, *, train_size: int, test_size: int, embargo: int,
                       holdout: int, anchored: bool = False) -> tuple[Fold, ...]:
    """Chronological folds over the first `n - holdout` observations."""
    if min(train_size, test_size) < 1 or embargo < 0 or holdout < 1:
        raise WalkForwardError("train/test >= 1, embargo >= 0 and a reserved holdout >= 1 are required")
    usable = n - holdout
    folds, k = [], 0
    while True:
        train_start = 0 if anchored else k * test_size
        train_end = k * test_size + train_size
        test_start = train_end + embargo
        test_end = test_start + test_size
        if test_end > usable:
            break
        folds.append(Fold(k, (train_start, train_end), (test_start, test_end)))
        k += 1
    if not folds:
        raise WalkForwardError("series too short for one fold with the reserved holdout")
    return tuple(folds)


def _series(candidates: dict) -> dict[str, list[Decimal]]:
    if not candidates:
        raise WalkForwardError("at least one candidate is required")
    out = {}
    for name, values in candidates.items():
        row = []
        for v in values:
            if v is None:
                raise WalkForwardError("NAV_INCOMPLETO: missing return")
            d = v if isinstance(v, Decimal) else Decimal(str(v))
            if not d.is_finite() or d <= -1:
                raise WalkForwardError("returns must be finite and greater than -1")
            row.append(d)
        out[str(name)] = row
    if len({len(r) for r in out.values()}) != 1:
        raise WalkForwardError("candidate series must be aligned (same length)")
    return out


def _mean(values) -> Decimal:
    return sum(values, Decimal(0)) / len(values)


def walk_forward(candidates: dict, *, train_size: int, test_size: int, embargo: int,
                 holdout: int, anchored: bool = False) -> dict:
    """Select per fold on the train window, apply on the next test window, stitch OOS."""
    series = _series(candidates)
    n = len(next(iter(series.values())))
    folds = walk_forward_folds(n, train_size=train_size, test_size=test_size,
                               embargo=embargo, holdout=holdout, anchored=anchored)
    usable = n - holdout
    seen = {name: row[:usable] for name, row in series.items()}  # holdout never read
    rows, oos, is_means, nav = [], [], [], [Decimal(1)]
    for fold in folds:
        a, b = fold.train
        scores = {name: _mean(row[a:b]) for name, row in seen.items()}
        chosen = min(scores, key=lambda name: (-scores[name], name))
        c, d = fold.test
        test_returns = seen[chosen][c:d]
        oos.extend(test_returns)
        is_means.append(scores[chosen])
        rows.append({"fold": fold.index, "train": fold.train, "test": fold.test,
                     "selected": chosen, "in_sample_mean": scores[chosen],
                     "out_of_sample_mean": _mean(test_returns)})
    for r in oos:
        nav.append(nav[-1] * (1 + r))
    is_mean, oos_mean = _mean(is_means), _mean(oos)
    return {"folds": rows, "oos_returns": oos, "oos_nav": nav,
            "oos_cumulative_return": nav[-1] - 1,
            "attempts": len(series) * len(folds),
            "holdout": (usable, n),
            "comparison": {"in_sample_mean": is_mean, "out_of_sample_mean": oos_mean,
                           "gap": is_mean - oos_mean, "oos_observations": len(oos)},
            "status": "MECHANICS_ONLY_NO_SIGNIFICANCE"}
