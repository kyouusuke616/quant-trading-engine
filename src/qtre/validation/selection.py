"""Attempt registry, parameter-sensitivity map and numeric verdict.

No trading logic. The registry counts every tried configuration (N for the
Deflated Sharpe); the verdict criteria are *proposals* until preregistered and
approved. Synthetic data can never yield a survival verdict.
"""

import hashlib
import json
from dataclasses import dataclass
from itertools import product
from pathlib import Path


class SelectionError(ValueError):
    """Raised on duplicate attempts, incomplete grids or invalid input."""


class AttemptRegistry:
    """Append-only list of attempts; N = len(registry)."""

    def __init__(self, records: list[dict] | None = None):
        self._records: list[dict] = []
        for record in records or []:
            self.register(**record)

    def register(self, *, strategy_id: str, params: dict, sharpe_per_period: float,
                 n_obs: int, note: str = "") -> int:
        key = (strategy_id, json.dumps(params, sort_keys=True))
        if any((r["strategy_id"], json.dumps(r["params"], sort_keys=True)) == key
               for r in self._records):
            raise SelectionError(f"duplicate attempt: {key}")
        self._records.append({"strategy_id": strategy_id, "params": params,
                              "sharpe_per_period": float(sharpe_per_period),
                              "n_obs": int(n_obs), "note": note})
        return len(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def sharpes(self) -> list[float]:
        return [r["sharpe_per_period"] for r in self._records]

    def to_jsonl(self) -> str:
        return "".join(json.dumps(r, sort_keys=True) + "\n" for r in self._records)

    def digest(self) -> str:
        return hashlib.sha256(self.to_jsonl().encode()).hexdigest()

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.to_jsonl(), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "AttemptRegistry":
        lines = Path(path).read_text(encoding="utf-8").splitlines()
        return cls([json.loads(line) for line in lines if line])


def sensitivity_map(grid: dict[tuple, float], threshold: float, min_fraction: float = 0.5) -> dict:
    """Classify each grid point as REGION, ISOLATED or FAIL.

    `grid` maps a parameter tuple to a metric; the keys must form a full
    Cartesian grid. A point passes when metric > threshold; it belongs to a
    REGION when at least `min_fraction` of its axis-adjacent neighbours pass,
    otherwise it is ISOLATED (a lucky point, not a plateau).
    """
    if not grid:
        raise SelectionError("empty grid")
    axes = [sorted({key[d] for key in grid}) for d in range(len(next(iter(grid))))]
    if set(product(*axes)) != set(grid):
        raise SelectionError("grid is not a full Cartesian product")
    points = {}
    for key, metric in grid.items():
        neighbours = []
        for d, axis in enumerate(axes):
            i = axis.index(key[d])
            for j in (i - 1, i + 1):
                if 0 <= j < len(axis):
                    neighbours.append(key[:d] + (axis[j],) + key[d + 1:])
        fraction = (sum(grid[n] > threshold for n in neighbours) / len(neighbours)
                    if neighbours else 0.0)
        passes = metric > threshold
        status = "FAIL" if not passes else ("REGION" if fraction >= min_fraction else "ISOLATED")
        points[key] = {"metric": metric, "status": status, "neighbour_pass_fraction": fraction}
    counts = {s: sum(p["status"] == s for p in points.values()) for s in ("REGION", "ISOLATED", "FAIL")}
    return {"points": points, "counts": counts, "threshold": threshold,
            "min_fraction": min_fraction, "has_region": counts["REGION"] > 0}


@dataclass(frozen=True)
class Criteria:
    """Proposed survival criteria (require preregistration/approval before use)."""
    dsr_min: float = 0.95
    ci_low_min: float = 0.0
    cost_multiplier_min: float = 2.0
    require_region: bool = True


def verdict(strategy_id: str, *, dsr, ci_low, cost_multiplier, has_region, synthetic: bool,
            criteria: Criteria = Criteria()) -> dict:
    """SOBREVIVE / NAO_SOBREVIVE / INCONCLUSIVO, with the number behind each test."""
    tests = {
        "dsr": (dsr, criteria.dsr_min, dsr is not None and dsr >= criteria.dsr_min),
        "ci_low": (ci_low, criteria.ci_low_min, ci_low is not None and ci_low > criteria.ci_low_min),
        "cost_multiplier": (cost_multiplier, criteria.cost_multiplier_min,
                            cost_multiplier is not None and cost_multiplier >= criteria.cost_multiplier_min),
        "region": (has_region, criteria.require_region,
                   has_region is not None and (has_region or not criteria.require_region)),
    }
    missing = [k for k, (v, _, _) in tests.items() if v is None]
    failed = [k for k, (v, _, ok) in tests.items() if v is not None and not ok]
    if synthetic:
        status = "INCONCLUSIVO_SINTETICO"
    elif missing:
        status = "INCONCLUSIVO"
    else:
        status = "NAO_SOBREVIVE" if failed else "SOBREVIVE"
    return {"strategy_id": strategy_id, "verdict": status, "synthetic": synthetic,
            "failed": failed, "missing": missing,
            "tests": {k: {"value": v, "required": r, "pass": ok} for k, (v, r, ok) in tests.items()}}
