"""Week 6 robustness tools against hand-calculated oracles."""

import tempfile
import unittest
from math import sqrt
from pathlib import Path
from statistics import NormalDist

from qtre.validation.inference import (InferenceError, block_bootstrap_ci, deflated_sharpe_ratio,
                                       expected_max_sharpe, mean_stat, return_moments)
from qtre.validation.selection import (AttemptRegistry, SelectionError, sensitivity_map, verdict)


class InferenceTests(unittest.TestCase):
    def test_moments_symmetric_two_point_series(self):
        m = return_moments([0.01, -0.01, 0.01, -0.01])
        self.assertAlmostEqual(m["sharpe"], 0.0, places=12)
        self.assertAlmostEqual(m["skew"], 0.0, places=12)
        self.assertAlmostEqual(m["kurtosis"], 1.0, places=12)

    def test_dsr_single_trial_normal_returns(self):
        # N=1 -> SR0=0; z = SR*sqrt(T-1)/sqrt(1+SR^2/2) = 0.1*10/sqrt(1.005)
        out = deflated_sharpe_ratio(0.1, 101, 0.0, 3.0, [0.1])
        self.assertEqual(out["sr0"], 0.0)
        self.assertAlmostEqual(out["z"], 1 / sqrt(1.005), places=12)
        self.assertAlmostEqual(out["dsr"], 0.8407, delta=1e-3)

    def test_expected_max_sharpe_two_trials_and_monotonic_in_n(self):
        manual = sqrt(0.02) * 0.5772156649015329 * NormalDist().inv_cdf(1 - 1 / (2 * 2.718281828459045))
        self.assertAlmostEqual(expected_max_sharpe([0.0, 0.2]), manual, places=12)
        few = expected_max_sharpe([0.0, 0.1, 0.2])
        many = expected_max_sharpe([0.0, 0.1, 0.2] * 10)
        self.assertGreater(many, few)
        self.assertEqual(expected_max_sharpe([0.3]), 0.0)

    def test_expected_max_sharpe_ten_trials_covers_both_terms(self):
        # Ten trial Sharpes alternating 0 and 1: mean 0.5, sample var = 2.5/9, sd = 0.527046.
        # Hand values: Phi^-1(0.9) = 1.281552; Phi^-1(1 - 1/(10e)) = Phi^-1(0.963212) ~ 1.7893.
        # SR0 = sd * ((1-g)*1.281552 + g*1.7893) = 0.527046 * 1.57464 ~ 0.8299.
        # With N=2 the (1-g) term is zero, so only N>2 exercises it.
        self.assertAlmostEqual(expected_max_sharpe([0.0, 1.0] * 5), 0.8299, delta=0.002)

    def test_more_trials_never_raise_dsr(self):
        base = deflated_sharpe_ratio(0.2, 252, 0.0, 3.0, [0.2])["dsr"]
        deflated = deflated_sharpe_ratio(0.2, 252, 0.0, 3.0, [0.2, 0.0, -0.1, 0.05, 0.1])["dsr"]
        self.assertLess(deflated, base)

    def test_rejects_non_finite_and_degenerate(self):
        with self.assertRaises(InferenceError):
            return_moments([0.01, float("nan"), 0.02])
        with self.assertRaises(InferenceError):
            return_moments([0.01, 0.01, 0.01])
        with self.assertRaises(InferenceError):
            deflated_sharpe_ratio(0.1, 2, 0.0, 3.0, [0.1])
        with self.assertRaises(InferenceError):  # 1 - 2*1 + 0 < 0
            deflated_sharpe_ratio(1.0, 100, 2.0, 1.0, [1.0])

    def test_bootstrap_full_length_block_is_rotation_invariant(self):
        data = [0.01, -0.02, 0.03, 0.0, 0.015, -0.005]
        out = block_bootstrap_ci(data, mean_stat, seed=1, block_length=len(data), n_resamples=200)
        self.assertAlmostEqual(out["low"], mean_stat(data), places=12)
        self.assertAlmostEqual(out["high"], mean_stat(data), places=12)

    def test_bootstrap_is_seeded_and_brackets_estimate(self):
        data = [0.01 * ((-1) ** i) + 0.002 * (i % 5) for i in range(60)]
        a = block_bootstrap_ci(data, mean_stat, seed=7)
        b = block_bootstrap_ci(data, mean_stat, seed=7)
        self.assertEqual(a, b)
        self.assertLessEqual(a["low"], a["estimate"])
        self.assertGreaterEqual(a["high"], a["estimate"])
        with self.assertRaises(InferenceError):
            block_bootstrap_ci(data, mean_stat, seed=1, block_length=0)


class SelectionTests(unittest.TestCase):
    def test_registry_counts_hashes_and_roundtrips(self):
        reg = AttemptRegistry()
        reg.register(strategy_id="mom", params={"k": 1}, sharpe_per_period=0.1, n_obs=100)
        reg.register(strategy_id="mom", params={"k": 2}, sharpe_per_period=0.2, n_obs=100)
        self.assertEqual(len(reg), 2)
        with self.assertRaises(SelectionError):
            reg.register(strategy_id="mom", params={"k": 1}, sharpe_per_period=0.3, n_obs=100)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "attempts.jsonl"
            reg.save(path)
            again = AttemptRegistry.load(path)
        self.assertEqual(again.digest(), reg.digest())
        self.assertEqual(again.sharpes(), [0.1, 0.2])

    def test_sensitivity_region_vs_isolated(self):
        grid = {(1,): 0.5, (2,): 0.6, (3,): 0.7, (4,): -0.2, (5,): 0.9}
        out = sensitivity_map(grid, threshold=0.0)
        self.assertEqual([out["points"][(k,)]["status"] for k in range(1, 6)],
                         ["REGION", "REGION", "REGION", "FAIL", "ISOLATED"])
        self.assertEqual(out["counts"], {"REGION": 3, "ISOLATED": 1, "FAIL": 1})
        with self.assertRaises(SelectionError):
            sensitivity_map({(1, 1): 1.0, (2, 2): 1.0}, 0.0)

    def test_verdict_cases(self):
        good = dict(dsr=0.97, ci_low=0.01, cost_multiplier=3.0, has_region=True)
        self.assertEqual(verdict("s", synthetic=False, **good)["verdict"], "SOBREVIVE")
        self.assertEqual(verdict("s", synthetic=True, **good)["verdict"], "INCONCLUSIVO_SINTETICO")
        bad = verdict("s", synthetic=False, **{**good, "dsr": 0.5})
        self.assertEqual((bad["verdict"], bad["failed"]), ("NAO_SOBREVIVE", ["dsr"]))
        edge = verdict("s", synthetic=False, **{**good, "ci_low": 0.0})  # strict: ci_low > 0
        self.assertEqual((edge["verdict"], edge["failed"]), ("NAO_SOBREVIVE", ["ci_low"]))
        gap = verdict("s", synthetic=False, **{**good, "ci_low": None})
        self.assertEqual((gap["verdict"], gap["missing"]), ("INCONCLUSIVO", ["ci_low"]))


if __name__ == "__main__":
    unittest.main()
