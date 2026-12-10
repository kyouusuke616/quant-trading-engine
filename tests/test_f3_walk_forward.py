import unittest
from decimal import Decimal as D

from qtre.validation.walk_forward import WalkForwardError, walk_forward, walk_forward_folds

A = ["0.01", "0.01", "0.01", "0.50", "-0.02", "-0.02", "0.03", "0.03", "0.90", "0.90"]
B = ["0", "0", "0", "0.90", "0.06", "0.04", "-0.01", "-0.01", "-0.90", "-0.90"]
KW = dict(train_size=3, test_size=2, embargo=1, holdout=2)


class WalkForwardTest(unittest.TestCase):
    def test_fold_geometry(self):
        folds = walk_forward_folds(10, **KW)
        self.assertEqual([(f.train, f.test) for f in folds],
                         [((0, 3), (4, 6)), ((2, 5), (6, 8))])
        for f in folds:
            self.assertGreaterEqual(f.test[0] - f.train[1], 1)
        self.assertEqual(walk_forward_folds(10, anchored=True, **KW)[1].train, (0, 5))

    def test_manual_oracle(self):
        r = walk_forward({"A": A, "B": B}, **KW)
        self.assertEqual([f["selected"] for f in r["folds"]], ["A", "B"])
        self.assertEqual(r["oos_returns"], [D("-0.02"), D("-0.02"), D("-0.01"), D("-0.01")])
        self.assertEqual(r["oos_nav"][-1], D("0.94128804"))
        self.assertEqual(r["oos_cumulative_return"], D("-0.05871196"))
        self.assertEqual(r["comparison"]["in_sample_mean"], D("0.165"))
        self.assertEqual(r["comparison"]["out_of_sample_mean"], D("-0.015"))
        self.assertEqual(r["comparison"]["gap"], D("0.18"))
        self.assertEqual((r["attempts"], r["holdout"]), (4, (8, 10)))

    def test_holdout_never_read(self):
        base = walk_forward({"A": A, "B": B}, **KW)
        mutated = walk_forward({"A": A[:8] + ["-0.99"] * 2, "B": B[:8] + ["9"] * 2}, **KW)
        self.assertEqual(base, mutated)

    def test_selection_ignores_test_window(self):
        a = list(A)
        a[4] = a[5] = "5"  # fold-0 test window; train selection must not change
        r = walk_forward({"A": a, "B": B}, **KW)
        self.assertEqual(r["folds"][0]["selected"], "A")

    def test_rejects_bad_inputs(self):
        with self.assertRaises(WalkForwardError):
            walk_forward({"A": A, "B": B[:-1]}, **KW)
        with self.assertRaises(WalkForwardError):
            walk_forward({"A": A[:3] + [None] + A[4:]}, **KW)
        with self.assertRaises(WalkForwardError):
            walk_forward({"A": A[:3] + ["NaN"] + A[4:]}, **KW)
        with self.assertRaises(WalkForwardError):
            walk_forward({"A": A[:6]}, **KW)
        with self.assertRaises(WalkForwardError):
            walk_forward_folds(10, train_size=3, test_size=2, embargo=1, holdout=0)


if __name__ == "__main__":
    unittest.main()
