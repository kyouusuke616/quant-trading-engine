import unittest

from qtre.panel import api


class ApiTests(unittest.TestCase):
    def test_simulate_replay_matches_and_incomplete_is_null(self):
        status, out = api.safe(api.simulate, {})
        self.assertEqual(status, 200)
        self.assertTrue(out["replay"]["verified"])
        self.assertEqual(out["nav_incomplete"], 1)
        gap = [n for n in out["nav"] if n["status"] != "COMPLETE"]
        self.assertIsNone(gap[0]["nav_brl"])
        self.assertIsNone(out["seeds"])

    def test_deterministic_and_costs_reduce_nav(self):
        a = api.safe(api.simulate, {"control": "equal_weight"})[1]
        b = api.safe(api.simulate, {"control": "equal_weight"})[1]
        self.assertEqual(a["manifest"]["run_id"], b["manifest"]["run_id"])
        high = api.safe(api.simulate, {"control": "equal_weight", "fees_bps": "100"})[1]
        self.assertLess(float(high["nav"][-1]["nav_brl"]), float(a["nav"][-1]["nav_brl"]))

    def test_cash_control_keeps_cash(self):
        out = api.safe(api.simulate, {"control": "cash"})[1]
        self.assertEqual(out["nav"][-1]["nav_brl"], "100000.00")

    def test_rejects_bad_input(self):
        for body in ([], {"fees_bps": "NaN"}, {"fees_bps": 9999}, {"fees_bps": True}, {"n_decisions": 1},
                     {"control": "x"}, {"fixture": "../etc/passwd"}, {"initial_cash": "Infinity"}):
            self.assertEqual(api.safe(api.simulate, body)[0], 400, body)

    def test_fixtures_expose_hash(self):
        status, out = api.fixtures()
        self.assertEqual(status, 200)
        self.assertEqual(len(out["fixtures"][0]["snapshot_hash"]), 64)

    def test_fundamentals_off_by_default(self):
        from qtre.panel import market
        orig = market.get_panel
        api.get_panel = lambda s: {"fundamentals": {"origin": "manual", "x": 1}}
        try:
            self.assertIsNone(api.ticker("BPAC11")[1]["fundamentals"])
            api.get_panel = lambda s: {"fundamentals": {"origin": "brapi", "x": 1}}
            self.assertIsNotNone(api.ticker("PETR4")[1]["fundamentals"])
        finally:
            api.get_panel = orig


if __name__ == "__main__":
    unittest.main()
