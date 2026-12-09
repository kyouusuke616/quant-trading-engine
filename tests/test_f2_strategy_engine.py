"""Strategies run through the same F1 engine, replay and audit."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qtre.backtest import run_f1_monthly, run_f2_control
from qtre.reporting import replay_f1, write_f1_run
from qtre.signals.strategy import MeanReversionZScore, Momentum12_2
from qtre.validation import audit_f1_run

from test_f2_controls import four_cycles


class StrategyEngineTests(unittest.TestCase):
    def setUp(self):
        self.snapshot, self.decisions = four_cycles()

    def test_default_and_explicit_momentum_are_identical(self):
        base = run_f1_monthly(self.snapshot, decision_ats=self.decisions)
        explicit = run_f1_monthly(self.snapshot, decision_ats=self.decisions, strategy=Momentum12_2())
        self.assertEqual(base["manifest"], explicit["manifest"])
        self.assertNotIn("strategy", base["manifest"])
        self.assertEqual(base["nav"], explicit["nav"])
        self.assertEqual(base["fills"], explicit["fills"])

    def test_mean_reversion_runs_replays_and_audits(self):
        strategy = MeanReversionZScore(20)
        result = run_f1_monthly(self.snapshot, decision_ats=self.decisions, strategy=strategy)
        manifest = result["manifest"]
        self.assertEqual(manifest["strategy"], {"strategy_id": "mean_reversion_zscore",
                                                "params": {"window": 20}})
        self.assertTrue(manifest["model_id"].endswith("+mean_reversion_zscore"))
        base = run_f1_monthly(self.snapshot, decision_ats=self.decisions)
        self.assertNotEqual(manifest["run_id"], base["manifest"]["run_id"])
        self.assertTrue(all(s.decision_at is not None for s in result["signals"]))
        with TemporaryDirectory() as tmp:
            root = write_f1_run(self.snapshot, result, Path(tmp) / "mr")
            self.assertEqual(replay_f1(root)["run_id"], manifest["run_id"])
            self.assertEqual(audit_f1_run(root)["status"], "VALID")

    def test_different_params_change_run_id(self):
        a = run_f1_monthly(self.snapshot, decision_ats=self.decisions,
                           strategy=MeanReversionZScore(20))["manifest"]["run_id"]
        b = run_f1_monthly(self.snapshot, decision_ats=self.decisions,
                           strategy=MeanReversionZScore(10))["manifest"]["run_id"]
        self.assertNotEqual(a, b)

    def test_plain_class_strategy_is_supported(self):
        class Plain:
            strategy_id = "plain_reversal"
            params = {"window": 20}

            def generate_signal(self, snapshot, *, decision_at, formation_session=None):
                return MeanReversionZScore(20).generate_signal(
                    snapshot, decision_at=decision_at, formation_session=formation_session)

        class Bare(Plain):
            strategy_id = "bare"
            params = None

        for cls, expected in ((Plain, {"window": 20}), (Bare, {})):
            manifest = run_f1_monthly(self.snapshot, decision_ats=self.decisions,
                                      strategy=cls())["manifest"]
            self.assertEqual(manifest["strategy"], {"strategy_id": cls.strategy_id, "params": expected})

    def test_control_cannot_be_combined_with_strategy(self):
        with self.assertRaises(ValueError):
            run_f1_monthly(self.snapshot, decision_ats=self.decisions, control_id="cash",
                           strategy=MeanReversionZScore())
        with self.assertRaises(TypeError):
            run_f1_monthly(self.snapshot, decision_ats=self.decisions, strategy=object())
        self.assertEqual(run_f2_control(self.snapshot, decision_ats=self.decisions,
                                        control_id="cash")["manifest"]["control_id"], "cash")


if __name__ == "__main__":
    unittest.main()
