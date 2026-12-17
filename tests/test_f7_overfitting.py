"""PBO (CSCV), MinTRL and Reality Check: exact oracles, invariances, rejections (synthetic only)."""

from math import log, sqrt
import random
import unittest

from qtre.validation.inference import InferenceError
from qtre.validation.overfitting import (SYNTHETIC_LABEL, min_track_record_length,
                                         overfitting_report, probability_of_backtest_overfitting,
                                         reality_check, sample_sufficiency)

# Hand-built oracle, T=8, S=4 blocks of 2 rows, N=3 columns:
#   A = [3,1 | 3,1 | -1,-3 | -1,-3], B = -A, C = [1,0] in every block.
# In-sample {0,1}: A best (SR 1.732), out of sample {2,3} A is worst -> omega 1/4, lambda -ln3.
# In-sample {2,3}: B best, out of sample B worst -> lambda -ln3.
# The four mixed choices ({0,2},{0,3},{1,2},{1,3}) give A and B mean 0 (tied, Sharpe 0) and C
# Sharpe 0.866 on both sides: C is in-sample best and out-of-sample best -> omega 3/4, lambda +ln3.
# PBO = 2/6 = 1/3; mean logit = (4 ln3 - 2 ln3) / 6 = ln3 / 3.
A = [3, 1, 3, 1, -1, -3, -1, -3]
ORACLE = [[a, -a, c] for a, c in zip(A, [1, 0] * 4)]


class PboTests(unittest.TestCase):
    def test_manual_oracle_s4_n3(self):
        result = probability_of_backtest_overfitting(ORACLE, blocks=4)
        self.assertEqual(result["n_combinations"], 6)
        self.assertAlmostEqual(result["pbo"], 1 / 3, places=14)
        self.assertEqual(len(result["logits_sorted"]), 6)
        for observed, expected in zip(result["logits_sorted"], [-log(3)] * 2 + [log(3)] * 4):
            self.assertAlmostEqual(observed, expected, places=12)
        self.assertAlmostEqual(result["logit_mean"], log(3) / 3, places=12)

    def test_invariant_to_column_permutation(self):
        base = probability_of_backtest_overfitting(ORACLE, blocks=4)
        for order in ((2, 0, 1), (1, 2, 0), (2, 1, 0)):
            shuffled = [[row[j] for j in order] for row in ORACLE]
            again = probability_of_backtest_overfitting(shuffled, blocks=4)
            self.assertEqual(again["pbo"], base["pbo"])
            self.assertEqual(again["logits_sorted"], base["logits_sorted"])

    def test_tied_in_sample_winners_split_weight_not_order(self):
        twin = [[a, a] for a in [0.5, -1.0, 2.0, 0.1, -0.7, 1.3, 0.2, -0.4]]
        first = probability_of_backtest_overfitting(twin, blocks=4)
        swapped = probability_of_backtest_overfitting([row[::-1] for row in twin], blocks=4)
        self.assertEqual(first["pbo"], swapped["pbo"])

    def test_independent_noise_averages_near_one_half_but_single_draws_vary_widely(self):
        # A single noise matrix is not informative: observed PBO ranged 0.11-0.98 across seeds
        # (N=10, T=160, S=8). Regression guard only: the mean over 12 fixed seeds was 0.557 when this
        # test was written, and the [0.4, 0.7] tolerance was chosen AFTER seeing that result.
        values = []
        for seed in range(12):
            rng = random.Random(seed)
            noise = [[rng.gauss(0, 1) for _ in range(10)] for _ in range(160)]
            values.append(probability_of_backtest_overfitting(noise, blocks=8)["pbo"])
        self.assertTrue(0.4 <= sum(values) / len(values) <= 0.7, values)
        self.assertGreater(max(values) - min(values), 0.3)

    def test_matches_an_independent_brute_force_implementation(self):
        from itertools import combinations
        rng = random.Random(99)
        t, n, s = 24, 4, 4
        data = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(t)]
        size = t // s

        def sharpe(values):
            mean = sum(values) / len(values)
            sd = (sum((x - mean) ** 2 for x in values) / (len(values) - 1)) ** 0.5
            return mean / sd

        lambdas = []
        for ins in combinations(range(s), s // 2):
            out = [b for b in range(s) if b not in ins]
            col = lambda blocks, j: [data[b * size + k][j] for b in blocks for k in range(size)]
            sr_in = [sharpe(col(ins, j)) for j in range(n)]
            sr_out = [sharpe(col(out, j)) for j in range(n)]
            j = sr_in.index(max(sr_in))
            omega = (sorted(sr_out).index(sr_out[j]) + 1) / (n + 1)
            lambdas.append(log(omega / (1 - omega)))
        expected = sum(v <= 0 for v in lambdas) / len(lambdas)
        self.assertEqual(probability_of_backtest_overfitting(data, blocks=s)["pbo"], expected)

    def test_invalid_inputs_are_rejected(self):
        good = [[1.0, 2.0]] * 8
        cases = [
            dict(rows=[[1.0]] * 8, blocks=4),                      # N < 2
            dict(rows=[[1.0, 2.0]] * 9, blocks=4),                 # T not divisible by S
            dict(rows=good, blocks=3),                             # odd S
            dict(rows=good, blocks=8),                             # one row per block
            dict(rows=[[1.0, float("nan")]] * 8, blocks=4),        # non-finite
            dict(rows=[[1.0, 2.0], [1.0]] * 4, blocks=4),          # ragged
        ]
        for case in cases:
            with self.subTest(case=case["blocks"]), self.assertRaises(InferenceError):
                probability_of_backtest_overfitting(case["rows"], blocks=case["blocks"])
        with self.assertRaisesRegex(InferenceError, "max_combinations"):
            probability_of_backtest_overfitting(ORACLE * 8, blocks=16, max_combinations=100)

    def test_zero_variance_selection_is_not_silently_scored(self):
        flat = [[0.1, 0.1]] * 8
        with self.assertRaises(InferenceError):
            probability_of_backtest_overfitting(flat, blocks=4)


class MinTrlTests(unittest.TestCase):
    def test_normal_case_closed_form(self):
        # SR=0.1, SR*=0, 95%: 1 + (1 + SR^2/2) * (z/SR)^2 with z = 1.6448536269514722.
        z = 1.6448536269514722
        expected = 1 + (1 + 0.1 ** 2 / 2) * (z / 0.1) ** 2
        result = min_track_record_length(0.1, periods_per_year=12)
        self.assertAlmostEqual(result["min_trl"], expected, places=9)
        self.assertAlmostEqual(result["min_trl"], 272.90711713658874, places=9)
        self.assertEqual(result["min_trl_periods"], 273)
        self.assertAlmostEqual(result["min_trl_years"], expected / 12, places=9)

    def test_skew_kurtosis_and_benchmark_enter_the_formula(self):
        z = 1.2815515655446004  # 90%
        sr, star, skew, kurt = 0.2, 0.05, -0.5, 5.0
        expected = 1 + (1 - skew * sr + (kurt - 1) / 4 * sr ** 2) * (z / (sr - star)) ** 2
        result = min_track_record_length(sr, skew=skew, kurtosis=kurt, benchmark_sharpe=star,
                                         confidence=0.90)
        self.assertAlmostEqual(result["min_trl"], expected, places=9)

    def test_higher_confidence_needs_a_longer_record(self):
        low = min_track_record_length(0.15, confidence=0.90)["min_trl"]
        high = min_track_record_length(0.15, confidence=0.99)["min_trl"]
        self.assertGreater(high, low)

    def test_sharpe_not_above_benchmark_or_bad_inputs_are_rejected(self):
        for kwargs in (dict(sharpe=0.0), dict(sharpe=-0.1), dict(sharpe=0.1, benchmark_sharpe=0.1),
                       dict(sharpe=float("inf")), dict(sharpe=0.1, confidence=0.4),
                       dict(sharpe=0.1, confidence=1.0), dict(sharpe=0.1, periods_per_year=0)):
            with self.subTest(kwargs=kwargs), self.assertRaises(InferenceError):
                min_track_record_length(**kwargs)

    def test_sample_sufficiency_flags_a_short_sample(self):
        weak = [0.012, -0.008, 0.011, -0.010, 0.009, -0.011, 0.012, -0.009]  # per-period Sharpe ~0.07
        result = sample_sufficiency(weak)
        self.assertEqual(result["n_obs"], 8)
        self.assertFalse(result["sufficient"])
        self.assertGreater(result["min_trl"], 400)
        # A very strong short sample (per-period Sharpe ~0.73) is genuinely sufficient at 8 obs.
        strong = sample_sufficiency([0.01, -0.005, 0.012, 0.0, 0.008, -0.002, 0.011, 0.004])
        self.assertTrue(strong["sufficient"])
        self.assertLess(strong["min_trl"], 8)


class RealityCheckTests(unittest.TestCase):
    def test_constant_positive_edge_has_zero_p_and_zero_edge_has_p_one(self):
        positive = reality_check([[1.0, 1.0]] * 6, seed=7)
        self.assertAlmostEqual(positive["statistic"], sqrt(6), places=12)
        self.assertEqual(positive["p_value"], 0.0)
        zero = reality_check([[0.0, 0.0]] * 6, seed=7)
        self.assertEqual(zero["statistic"], 0.0)
        self.assertEqual(zero["p_value"], 1.0)

    def test_seed_is_required_and_reproducible(self):
        rng = random.Random(1)
        data = [[rng.gauss(0, 1) for _ in range(4)] for _ in range(60)]
        with self.assertRaises(TypeError):
            reality_check(data)  # seed is keyword-only and mandatory
        self.assertEqual(reality_check(data, seed=3), reality_check(data, seed=3))

    def test_invariant_to_column_order_and_detects_a_real_edge(self):
        rng = random.Random(2)
        noise = [[rng.gauss(0, 1) for _ in range(3)] + [rng.gauss(1.0, 1)] for _ in range(120)]
        base = reality_check(noise, seed=11)
        shuffled = reality_check([row[::-1] for row in noise], seed=11)
        self.assertEqual(base["p_value"], shuffled["p_value"])
        self.assertEqual(base["statistic"], shuffled["statistic"])
        self.assertLess(base["p_value"], 0.05)
        nothing = [[rng.gauss(0, 1) for _ in range(4)] for _ in range(120)]
        self.assertGreater(reality_check(nothing, seed=11)["p_value"], 0.05)

    def test_invalid_inputs_are_rejected(self):
        for kwargs in (dict(differentials=[[1.0]] * 2), dict(differentials=[[float("nan")]] * 5),
                       dict(differentials=[[1.0]] * 5, block_length=9),
                       dict(differentials=[[1.0]] * 5, n_resamples=10)):
            with self.subTest(kwargs=kwargs), self.assertRaises(InferenceError):
                reality_check(seed=1, **kwargs)


class ReportTests(unittest.TestCase):
    def test_synthetic_runs_are_labelled_inconclusive_and_informative(self):
        rng = random.Random(5)
        data = [[rng.gauss(0.001, 0.01) for _ in range(4)] for _ in range(64)]
        report = overfitting_report(data, baseline_index=0, seed=9, synthetic=True, blocks=8,
                                    periods_per_year=252)
        self.assertEqual(report["status"], SYNTHETIC_LABEL)
        self.assertTrue(report["informative_only"])
        self.assertEqual(report["n_attempts"], 4)
        self.assertIn("all attempts registered", report["assumptions"])
        real = overfitting_report(data, baseline_index=0, seed=9, synthetic=False, blocks=8)
        self.assertEqual(real["status"], "INFORMATIVO")
        with self.assertRaises(InferenceError):
            overfitting_report(data, baseline_index=4, seed=9, synthetic=True)


if __name__ == "__main__":
    unittest.main()
