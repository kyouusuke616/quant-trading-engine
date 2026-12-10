"""Strategy interface, mean-reversion oracle and causality checks."""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import json
from math import sqrt
from pathlib import Path
import unittest

from qtre.data.snapshot import parse_snapshot
from qtre.signals import momentum_12_2
from qtre.signals.strategy import MeanReversionZScore, Momentum12_2, Strategy

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "synthetic_f1_monthly_v1.json"
DECISION = datetime(2025, 3, 31, 20, 7, tzinfo=timezone.utc)


def _at(v):
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(FIXTURE.read_text())
        self.snapshot = parse_snapshot(self.payload)

    def test_protocol_and_momentum_equivalence(self):
        for strategy in (Momentum12_2(), MeanReversionZScore()):
            self.assertIsInstance(strategy, Strategy)
        self.assertEqual(
            Momentum12_2().generate_signal(self.snapshot, decision_at=DECISION),
            momentum_12_2(self.snapshot, decision_at=DECISION))

    def test_manual_zscore_oracle(self):
        window = 20
        signals = MeanReversionZScore(window).generate_signal(self.snapshot, decision_at=DECISION)
        eligible = [s for s in signals if s.eligible]
        self.assertTrue(eligible)
        sig = eligible[0]
        sessions = sorted({r["session"] for r in self.payload["bars"]
                           if r["instrument_id"] == sig.instrument_id and _at(r["available_at"]) <= DECISION})
        closes = {r["session"]: Decimal(str(r["close"])) for r in self.payload["bars"]
                  if r["instrument_id"] == sig.instrument_id}
        last = [closes[d] for d in sessions[-window:]]
        mean = sum(last) / window
        std = sqrt(sum((c - mean) ** 2 for c in last) / window)
        self.assertAlmostEqual(float(sig.score), float(-(last[-1] - mean)) / std, places=9)
        self.assertLessEqual(sig.input_max_available_at, DECISION)

    def test_future_data_cannot_change_signal(self):
        strategy = MeanReversionZScore()
        before = strategy.generate_signal(self.snapshot, decision_at=DECISION)
        changed = deepcopy(self.payload)
        for r in changed["bars"]:
            if _at(r["available_at"]) > DECISION:
                r.update(open=9999, high=9999, low=9999, close=9999)
        after = strategy.generate_signal(parse_snapshot(changed), decision_at=DECISION)
        self.assertEqual(before, after)

    def test_flat_window_is_ineligible_and_bad_window_rejected(self):
        flat = deepcopy(self.payload)
        target = next(s.instrument_id for s in MeanReversionZScore().generate_signal(
            self.snapshot, decision_at=DECISION) if s.eligible)
        for r in flat["bars"]:
            if r["instrument_id"] == target and _at(r["available_at"]) <= DECISION:
                r.update(open=10, high=10, low=10, close=10)
        sig = {s.instrument_id: s for s in MeanReversionZScore().generate_signal(
            parse_snapshot(flat), decision_at=DECISION)}[target]
        self.assertFalse(sig.eligible)
        self.assertEqual(sig.reason, "zero_variance")
        with self.assertRaises(ValueError):
            MeanReversionZScore(2)


if __name__ == "__main__":
    unittest.main()
