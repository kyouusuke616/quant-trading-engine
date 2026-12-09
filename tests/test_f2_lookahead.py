"""Look-ahead counterexamples: prefix invariance, t-1 dependence, crystal ball."""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import unittest

from qtre.backtest import run_f1, run_f1_monthly
from qtre.data.snapshot import parse_snapshot
from qtre.signals import momentum_12_2


FIXTURE = Path(__file__).resolve().parents[1] / "examples/synthetic_f1_monthly_v1.json"
DECISIONS = tuple(datetime(2025, month, day, 20, 7, tzinfo=timezone.utc)
                  for month, day in ((1, 31), (2, 28), (3, 31)))


def _at(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _known(row, decision_at):
    return _at(row["available_at"]) <= decision_at


def _prefix(payload, decision_at):
    """Keep only rows a researcher could hold at ``decision_at``."""
    cut = deepcopy(payload)
    for table in ("bars", "opens", "actions", "memberships"):
        cut[table] = [r for r in cut[table] if _known(r, decision_at)]
    return cut


def _scores(payload, decision_at):
    return [(s.instrument_id, s.score, s.reason, s.input_keys, s.input_max_available_at)
            for s in momentum_12_2(parse_snapshot(payload), decision_at=decision_at)]


class LookaheadTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(FIXTURE.read_text())

    def test_signal_on_prefix_equals_signal_on_full_series(self):
        for decision_at in DECISIONS:
            with self.subTest(decision_at=decision_at.isoformat()):
                prefix = _prefix(self.payload, decision_at)
                self.assertLess(len(prefix["bars"]), len(self.payload["bars"]))
                self.assertEqual(_scores(prefix, decision_at), _scores(self.payload, decision_at))

    def test_orders_at_t_depend_only_on_information_before_t(self):
        decision_at = DECISIONS[0]
        baseline = run_f1(parse_snapshot(self.payload), decision_at=decision_at)["orders"]
        self.assertTrue(baseline)
        changed = deepcopy(self.payload)
        touched = 0
        for table in ("bars", "opens"):
            for row in changed[table]:
                if not _known(row, decision_at):
                    touched += 1
                    for key in ("open", "high", "low", "close", "open_price"):
                        if key in row:
                            row[key] = 777
        self.assertGreater(touched, 0)
        for row in changed["actions"]:
            if not _known(row, decision_at):
                touched += 1
                row["ratio"] = 7
        after = run_f1(parse_snapshot(changed), decision_at=decision_at)
        self.assertEqual(after["orders"], baseline)
        self.assertTrue(all(s.input_max_available_at <= decision_at for s in after["signals"]))

    def test_crystal_ball_future_data_earns_no_perfect_profit(self):
        target, first_open = "SYN-003", DECISIONS[0]
        jumped = deepcopy(self.payload)
        for table in ("bars", "opens"):
            for row in jumped[table]:
                if row["instrument_id"] == target and not _known(row, first_open):
                    for key in ("open", "high", "low", "close", "open_price"):
                        if key in row:
                            row[key] = row[key] * 3
        def first_cycle(payload):
            result = run_f1_monthly(parse_snapshot(payload), decision_ats=DECISIONS)
            return result, [o for o in result["orders"] if o["order_id"].startswith("O-")]
        base_result, base_orders = first_cycle(self.payload)
        jump_result, jump_orders = first_cycle(jumped)
        self.assertEqual(jump_orders, base_orders)  # future jump cannot steer orders
        # Perfect foresight: all-in on the target at the first execution open.
        def target_opens(payload):
            return sorted((r for r in payload["opens"] if r["instrument_id"] == target
                           and r["session"] > "2025-01-31"), key=lambda r: r["session"])
        oracle = (Decimal(str(target_opens(jumped)[-1]["open_price"]))
                  / Decimal(str(target_opens(self.payload)[0]["open_price"])) - 1)
        self.assertGreater(oracle, Decimal("1.5"))
        initial = Decimal("100000")
        engine = jump_result["nav"][-1]["nav_brl"] / initial - 1
        self.assertLess(engine, oracle / 10)
        self.assertEqual(jump_result["nav"][0]["status"], "COMPLETE")


if __name__ == "__main__":
    unittest.main()
