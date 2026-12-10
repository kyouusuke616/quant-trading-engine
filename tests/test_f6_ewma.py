"""EWMA volatility: hand oracles, causality and engine integration."""

import json
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

from qtre.backtest import run_f1_monthly
from qtre.data.snapshot import parse_snapshot
from qtre.reporting import replay_f1, write_f1_run
from qtre.signals.ewma import EwmaLowVolatility, ewma_volatility, vol_target_exposure
from qtre.signals.strategy import Strategy
from qtre.validation import audit_f1_run

from test_f2_controls import four_cycles

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "synthetic_f1_monthly_v1.json"
DECISION = datetime(2025, 3, 31, 20, 7, tzinfo=timezone.utc)


def _at(v):
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


class EwmaTests(unittest.TestCase):
    def test_manual_recursion(self):
        # s2_1 = 0.0004 ; s2_2 = 0.94*0.0004 + 0.06*0.0001 = 0.000382
        self.assertAlmostEqual(ewma_volatility([0.02, -0.01]), sqrt(0.000382), places=14)
        self.assertEqual(ewma_volatility([0.1]), 0.1)
        for bad in ([], [float("nan")]):
            with self.assertRaises(ValueError):
                ewma_volatility(bad)
        with self.assertRaises(ValueError):
            ewma_volatility([0.1], lam=1.0)

    def test_vol_target_exposure(self):
        # daily 1% -> annual 0.01*sqrt(252)=15.87%; target 10% -> 0.6299, 30% -> capped at 1
        self.assertAlmostEqual(vol_target_exposure(0.01, 0.10), 0.10 / (0.01 * sqrt(252)), places=14)
        self.assertEqual(vol_target_exposure(0.01, 0.30), 1.0)
        with self.assertRaises(ValueError):
            vol_target_exposure(0.0, 0.1)

    def test_signal_oracle_and_protocol(self):
        payload = json.loads(FIXTURE.read_text())
        snapshot = parse_snapshot(payload)
        strategy = EwmaLowVolatility(window=20)
        self.assertIsInstance(strategy, Strategy)
        eligible = [s for s in strategy.generate_signal(snapshot, decision_at=DECISION) if s.eligible]
        self.assertTrue(eligible)
        sig = eligible[0]
        closes = {r["session"]: float(r["close"]) for r in payload["bars"]
                  if r["instrument_id"] == sig.instrument_id and _at(r["available_at"]) <= DECISION}
        last = [closes[d] for d in sorted(closes)[-20:]]
        rets = [b / a - 1 for a, b in zip(last, last[1:])]
        var = rets[0] ** 2
        for r in rets[1:]:
            var = 0.94 * var + 0.06 * r * r
        self.assertAlmostEqual(float(sig.score), -sqrt(var), places=9)
        self.assertLessEqual(sig.input_max_available_at, DECISION)

    def test_future_data_cannot_change_signal(self):
        payload = json.loads(FIXTURE.read_text())
        strategy = EwmaLowVolatility(window=20)
        before = strategy.generate_signal(parse_snapshot(payload), decision_at=DECISION)
        changed = deepcopy(payload)
        for r in changed["bars"]:
            if _at(r["available_at"]) > DECISION:
                r.update(open=9999, high=9999, low=9999, close=9999)
        self.assertEqual(before, strategy.generate_signal(parse_snapshot(changed), decision_at=DECISION))

    def test_runs_replays_and_audits_in_f1_engine(self):
        snapshot, decisions = four_cycles()
        result = run_f1_monthly(snapshot, decision_ats=decisions, strategy=EwmaLowVolatility(20))
        manifest = result["manifest"]
        self.assertEqual(manifest["strategy"]["strategy_id"], "ewma_low_volatility")
        self.assertEqual(manifest["strategy"]["params"], {"window": 20, "lam": 0.94})
        with TemporaryDirectory() as tmp:
            root = write_f1_run(snapshot, result, Path(tmp) / "ewma")
            self.assertEqual(replay_f1(root)["run_id"], manifest["run_id"])
            self.assertEqual(audit_f1_run(root)["status"], "VALID")


if __name__ == "__main__":
    unittest.main()


class VolTargetEngineTests(unittest.TestCase):
    def setUp(self):
        from qtre.signals.ewma import EwmaVolTarget
        self.cls = EwmaVolTarget
        self.snapshot, self.decisions = four_cycles()

    def _orders(self, strategy):
        return run_f1_monthly(self.snapshot, decision_ats=self.decisions, strategy=strategy)

    def test_scale_matches_manual_basket_oracle(self):
        from decimal import ROUND_DOWN, Decimal
        strategy = self.cls(window=30, target_annual=0.05)
        decision = self.decisions[0]
        signals = EwmaLowVolatility(30).generate_signal(self.snapshot, decision_at=decision)
        selected = tuple(sorted((s for s in signals if s.eligible), key=lambda s: (-s.score, s.instrument_id))[:10])
        past = [r["session"] for r in self.snapshot.payload["calendar"]["sessions"]
                if _at(r["close_at"]) <= decision][-30:]
        closes = {(r["instrument_id"], r["session"]): float(r["close"]) for r in self.snapshot.payload["bars"]}
        basket = [sum(closes[(s.instrument_id, past[i])] / closes[(s.instrument_id, past[i - 1])] - 1
                      for s in selected) / len(selected) for i in range(1, 30)]
        var = basket[0] ** 2
        for r in basket[1:]:
            var = 0.94 * var + 0.06 * r * r
        expected = Decimal(repr(min(1.0, 0.05 / (sqrt(var) * sqrt(252))))).quantize(Decimal("0.0001"), rounding=ROUND_DOWN)
        got = strategy.exposure_scale(self.snapshot, decision_at=decision, formation_session=None,
                                      selected=selected)
        self.assertEqual(got, expected)
        self.assertTrue(0 < got <= 1)

    def test_high_target_equals_low_vol_ranking_and_low_target_shrinks_weights(self):
        from decimal import Decimal
        base = self._orders(EwmaLowVolatility(30))
        loose = self._orders(self.cls(window=30, target_annual=1000.0))
        tight = self._orders(self.cls(window=30, target_annual=0.001))
        self.assertTrue(base["orders"])
        self.assertEqual([o["target_weight"] for o in base["orders"]],
                         [o["target_weight"] for o in loose["orders"]])
        self.assertEqual(base["fills"], loose["fills"])
        self.assertTrue(all(t["target_weight"] < b["target_weight"]
                            for t, b in zip(tight["orders"], base["orders"]) if t["side"] == "buy"
                            and b["side"] == "buy" and b["target_weight"] > Decimal(0)))
        with TemporaryDirectory() as tmp:
            root = write_f1_run(self.snapshot, tight, Path(tmp) / "vt")
            self.assertEqual(replay_f1(root)["run_id"], tight["manifest"]["run_id"])
            self.assertEqual(audit_f1_run(root)["status"], "VALID")
        self.assertEqual(tight["manifest"]["strategy"]["params"],
                         {"window": 30, "lam": 0.94, "target_annual": 0.001})

    def test_invalid_scale_is_rejected(self):
        from qtre.signals.strategy import exposure_scale

        class Bad:
            strategy_id = "bad"
            params = {}

            def generate_signal(self, *a, **k):
                return ()

            def exposure_scale(self, *a, **k):
                return 1.5
        with self.assertRaises(ValueError):
            exposure_scale(Bad(), self.snapshot, decision_at=self.decisions[0],
                           formation_session="x", selected=())
