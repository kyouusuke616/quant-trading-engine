"""Manual oracles for the robustness module (Semana 6). Synthetic mechanics only."""

import unittest
from math import nan, inf, sqrt

from qtre.validation.robustness import (
    AttemptRegistry, RobustnessError, block_bootstrap_ci, deflated_sharpe_ratio,
    expected_max_sharpe, probabilistic_sharpe_ratio, sample_moments,
    sensitivity_map, strategy_verdict,
)


def _record(reg, params, status="COMPLETED", sharpe=None):
    return reg.record(hypothesis="H1", strategy_id="momentum_12_2", params=params,
                      status=status, sharpe=sharpe, seed=None, seed_reason="deterministic")


class RegistryTests(unittest.TestCase):
    def test_counts_distinct_configs_including_failed_and_discarded(self):
        reg = AttemptRegistry()
        _record(reg, {"k": 1}, sharpe=0.1)
        _record(reg, {"k": 2}, status="FAILED")
        _record(reg, {"k": 3}, status="DISCARDED", sharpe=0.3)
        self.assertEqual(reg.n_trials(), 3)

    def test_identical_repeat_logged_but_not_counted_twice(self):
        reg = AttemptRegistry()
        _record(reg, {"k": 1}, sharpe=0.1)
        again = _record(reg, {"k": 1}, sharpe=0.1)
        self.assertEqual(len(reg.rows), 2)
        self.assertEqual(reg.n_trials(), 1)
        self.assertEqual(again["repeat_of"], 0)

    def test_changed_config_is_new_attempt_and_keeps_earlier_row(self):
        reg = AttemptRegistry()
        first = _record(reg, {"k": 1})
        _record(reg, {"k": 2})
        self.assertEqual(reg.rows[0], first)
        self.assertEqual(reg.n_trials(), 2)

    def test_null_seed_requires_reason_and_bad_status_rejected(self):
        reg = AttemptRegistry()
        with self.assertRaises(RobustnessError):
            reg.record(hypothesis="H", strategy_id="s", params={}, status="COMPLETED")
        with self.assertRaises(RobustnessError):
            reg.record(hypothesis="H", strategy_id="s", params={}, status="WIN",
                       seed_reason="x")

    def test_digest_changes_when_an_attempt_is_added(self):
        reg = AttemptRegistry()
        _record(reg, {"k": 1})
        before = reg.digest()
        _record(reg, {"k": 2})
        self.assertNotEqual(before, reg.digest())


class SharpeTests(unittest.TestCase):
    def test_moments_hand_computed(self):
        m = sample_moments([1, 2, 3, 4])
        self.assertAlmostEqual(m["mean"], 2.5)
        self.assertAlmostEqual(m["std"], sqrt(5 / 3))          # (2.25+.25+.25+2.25)/3
        self.assertAlmostEqual(m["sharpe"], 2.5 / sqrt(5 / 3))
        self.assertAlmostEqual(m["skewness"], 0.0)
        self.assertAlmostEqual(m["kurtosis"], 2.5625 / 1.5625)  # m4/m2^2 = 1.64

    def test_zero_variance_and_non_finite_rejected(self):
        with self.assertRaises(RobustnessError):
            sample_moments([1, 1, 1, 1])
        for bad in (nan, inf, None):
            with self.assertRaises(RobustnessError):
                sample_moments([1, 2, 3, bad])

    def test_psr_equal_to_benchmark_is_one_half(self):
        self.assertAlmostEqual(probabilistic_sharpe_ratio(0.2, 0.2, 101), 0.5)

    def test_psr_hand_value(self):
        # z = 0.2*sqrt(100)/sqrt(1+0.02) = 1.9803; Phi(1.98)=0.97615 (+0.0000169)
        self.assertAlmostEqual(probabilistic_sharpe_ratio(0.2, 0.0, 101), 0.97617, places=4)

    def test_psr_rejects_bad_inputs(self):
        with self.assertRaises(RobustnessError):
            probabilistic_sharpe_ratio(0.1, 0, 1)
        with self.assertRaises(RobustnessError):
            probabilistic_sharpe_ratio(nan, 0, 50)
        with self.assertRaises(RobustnessError):  # 1 - skew*sr + (k-1)/4 sr^2 <= 0
            probabilistic_sharpe_ratio(10, 0, 50, skewness=1.0, kurtosis=1.0)

    def test_expected_max_sharpe_oracles(self):
        self.assertEqual(expected_max_sharpe(1, 5.0), 0.0)
        # N=2: (1-g)*Phi^-1(0.5)=0; g*Phi^-1(1-1/(2e)); Phi^-1(0.81606)~0.90045
        self.assertAlmostEqual(expected_max_sharpe(2, 1.0), 0.51976, places=3)
        self.assertAlmostEqual(expected_max_sharpe(2, 4.0), 2 * 0.51976, places=3)

    def test_more_trials_raise_the_benchmark(self):
        self.assertLess(expected_max_sharpe(2, 1.0), expected_max_sharpe(10, 1.0))
        self.assertLess(expected_max_sharpe(10, 1.0), expected_max_sharpe(100, 1.0))

    def test_dsr_with_single_trial_equals_psr_against_zero(self):
        rets = [0.01, -0.005, 0.02, 0.004, -0.001, 0.012, 0.007, -0.003]
        reg = AttemptRegistry()
        _record(reg, {"k": 1}, sharpe=0.1)
        out = deflated_sharpe_ratio(rets, reg)
        m = sample_moments(rets)
        self.assertEqual(out["n_trials"], 1)
        self.assertAlmostEqual(out["dsr"], probabilistic_sharpe_ratio(
            m["sharpe"], 0.0, m["n_obs"], m["skewness"], m["kurtosis"]))

    def test_dsr_falls_as_n_grows_for_same_returns(self):
        rets = [0.01, -0.005, 0.02, 0.004, -0.001, 0.012, 0.007, -0.003]
        small, large = AttemptRegistry(), AttemptRegistry()
        for k, s in enumerate((0.0, 0.2)):
            _record(small, {"k": k}, sharpe=s)
        for k, s in enumerate((0.0, 0.2, 0.1, 0.3, -0.1, 0.25, 0.05, 0.15)):
            _record(large, {"k": k}, sharpe=s)
        self.assertGreater(deflated_sharpe_ratio(rets, small)["dsr"],
                           deflated_sharpe_ratio(rets, large)["dsr"])

    def test_dsr_requires_trial_sharpes_when_n_gt_one(self):
        reg = AttemptRegistry()
        _record(reg, {"k": 1}, sharpe=0.1)
        _record(reg, {"k": 2}, status="FAILED")  # counted in N, no Sharpe
        with self.assertRaises(RobustnessError):
            deflated_sharpe_ratio([0.01, 0.02, -0.01, 0.0, 0.01], reg)
        with self.assertRaises(RobustnessError):
            deflated_sharpe_ratio([0.01, 0.02, -0.01, 0.0, 0.01], AttemptRegistry())


class BootstrapTests(unittest.TestCase):
    def mean(self, xs):
        return sum(xs) / len(xs)

    def test_full_length_block_reproduces_series(self):
        out = block_bootstrap_ci([1, 2], self.mean, block_length=2, n_resamples=50, seed=1)
        self.assertEqual((out["lower"], out["upper"], out["estimate"]), (1.5, 1.5, 1.5))

    def test_constant_series_has_degenerate_interval(self):
        out = block_bootstrap_ci([3] * 10, self.mean, block_length=3, n_resamples=100, seed=7)
        self.assertEqual((out["lower"], out["upper"]), (3.0, 3.0))

    def test_same_seed_same_result_and_seed_recorded(self):
        data = [0.01, -0.02, 0.03, 0.0, 0.015, -0.01, 0.02, 0.005]
        a = block_bootstrap_ci(data, self.mean, block_length=2, n_resamples=200, seed=42)
        b = block_bootstrap_ci(data, self.mean, block_length=2, n_resamples=200, seed=42)
        self.assertEqual(a, b)
        self.assertEqual(a["seed"], 42)

    def test_interval_bounds_and_ordering(self):
        data = [0.01, -0.02, 0.03, 0.0, 0.015, -0.01, 0.02, 0.005]
        out = block_bootstrap_ci(data, self.mean, block_length=1, n_resamples=300, seed=3)
        self.assertLessEqual(out["lower"], out["upper"])
        self.assertGreaterEqual(out["lower"], min(data))
        self.assertLessEqual(out["upper"], max(data))

    def test_invalid_arguments_rejected(self):
        for kwargs in ({"block_length": 0}, {"block_length": 5}, {"n_resamples": 0},
                       {"confidence": 1.0}):
            args = {"block_length": 1, "n_resamples": 10, "seed": 1, **kwargs}
            with self.assertRaises(RobustnessError):
                block_bootstrap_ci([1, 2, 3], self.mean, **args)
        with self.assertRaises(RobustnessError):
            block_bootstrap_ci([1, nan, 3], self.mean, block_length=1, n_resamples=5, seed=1)


class SensitivityTests(unittest.TestCase):
    def test_isolated_peak(self):
        out = sensitivity_map({(0,): 1.0, (1,): 3.0, (2,): 2.8})
        # threshold = 3 - 0.25*3 = 2.25; neighbour (0,)=1.0 is not close
        self.assertEqual(out["best"], (1,))
        self.assertEqual(out["label"], "PONTO_ISOLADO")
        self.assertAlmostEqual(out["threshold"], 2.25)

    def test_plateau_is_region(self):
        out = sensitivity_map({(0,): 2.9, (1,): 3.0, (2,): 2.8})
        self.assertEqual(out["label"], "REGIAO")

    def test_two_axes_use_only_orthogonal_neighbours(self):
        grid = {(0, 0): 1.0, (0, 1): 2.9, (1, 0): 2.8, (1, 1): 3.0, (2, 2): -5.0}
        out = sensitivity_map(grid)
        self.assertEqual(out["best"], (1, 1))
        self.assertEqual(out["neighbours"], [(0, 1), (1, 0)])  # (2,2) is diagonal-far
        self.assertEqual(out["label"], "REGIAO")

    def test_single_cell_is_inconclusive_and_bad_input_rejected(self):
        self.assertEqual(sensitivity_map({(0,): 1.0})["label"], "INCONCLUSIVO")
        with self.assertRaises(RobustnessError):
            sensitivity_map({})
        with self.assertRaises(RobustnessError):
            sensitivity_map({(0,): nan})
        with self.assertRaises(RobustnessError):
            sensitivity_map({(0,): 1.0, (0, 1): 2.0})


class VerdictTests(unittest.TestCase):
    base = dict(dsr=0.99, ci_lower=0.001, sensitivity_label="REGIAO", n_obs=300, min_obs=120)

    def test_synthetic_is_capped_at_inconclusive(self):
        self.assertEqual(strategy_verdict(**self.base)["verdict"], "INCONCLUSIVO")

    def test_survives_only_when_every_criterion_holds(self):
        self.assertEqual(strategy_verdict(**self.base, synthetic=False)["verdict"], "SOBREVIVE")
        for change in ({"dsr": 0.5}, {"ci_lower": -0.001}, {"sensitivity_label": "PONTO_ISOLADO"}):
            out = strategy_verdict(**{**self.base, **change}, synthetic=False)
            self.assertEqual(out["verdict"], "NAO_SOBREVIVE", change)

    def test_short_sample_is_inconclusive_not_negative(self):
        out = strategy_verdict(**{**self.base, "n_obs": 10}, synthetic=False)
        self.assertEqual(out["verdict"], "INCONCLUSIVO")


if __name__ == "__main__":
    unittest.main()
