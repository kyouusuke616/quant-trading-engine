"""Metrics against hand-calculated oracles (Decimal exact, floats to 1e-12)."""

import unittest
from decimal import Decimal as D

from qtre.validation.metrics import (MetricsError, annualized_return, annualized_volatility,
                                     cumulative_return, describe_nav, drawdown_series,
                                     exposure, max_drawdown, period_returns, sharpe_ratio, turnover)

NAV = [D("100"), D("110"), D("99"), D("121"), D("108.9")]


class MetricsTests(unittest.TestCase):
    def test_returns_and_cumulative_exact(self):
        rets = period_returns(NAV)
        self.assertEqual(rets[:2], [D("0.1"), D("-0.1")])
        self.assertEqual(rets[3], D("-0.1"))
        self.assertEqual(cumulative_return(NAV), D("0.089"))

    def test_zero_cost_cumulative_matches_manual_cash_ratio(self):
        self.assertEqual(cumulative_return([D("100000.00"), D("101234.56")]), D("0.0123456"))

    def test_drawdown_exact(self):
        dd = max_drawdown(NAV)
        self.assertEqual(dd["max_drawdown"], D("-0.1"))
        self.assertEqual((dd["peak_index"], dd["trough_index"], dd["duration"]), (1, 2, 1))
        self.assertEqual(drawdown_series(NAV), [0, 0, D("-0.1"), 0, D("-0.1")])
        self.assertEqual(max_drawdown([D(1), D(2), D(3)])["max_drawdown"], 0)

    def test_drawdown_duration_and_underwater(self):
        dd = max_drawdown([D(100), D(80), D(90), D(95), D(100), D(70)])
        self.assertEqual(dd["max_drawdown"], D("-0.3"))
        self.assertEqual((dd["peak_index"], dd["trough_index"], dd["duration"]), (4, 5, 1))
        self.assertEqual(dd["longest_underwater"], 3)

    def test_annualized_metrics_hand_values(self):
        nav = [D(100), D(110), D(110)]  # returns 0.1, 0.0
        self.assertAlmostEqual(annualized_return(nav, 12), 1.1 ** 6 - 1, places=12)
        self.assertAlmostEqual(annualized_volatility(nav, 12), (0.005 * 12) ** 0.5, places=12)
        self.assertAlmostEqual(sharpe_ratio(nav, 12, 0), 0.05 / 0.005 ** 0.5 * 12 ** 0.5, places=12)

    def test_sharpe_uses_geometric_risk_free(self):
        nav = [D(100), D(110), D(110)]
        rf = 1.1 ** (1 / 12) - 1
        mean = (0.1 - rf + 0.0 - rf) / 2
        expected = mean / (((0.1 - rf - mean) ** 2 + (0 - rf - mean) ** 2) ** 0.5) * 12 ** 0.5
        self.assertAlmostEqual(sharpe_ratio(nav, 12, 0.1), expected, places=12)

    def test_rejections(self):
        flat = [D(100), D(100), D(100)]
        for bad in ([D(100), None, D(101)], [D(100)], [D(100), D(0)], [D(100), D("NaN")]):
            with self.assertRaises(MetricsError):
                cumulative_return(bad)
        with self.assertRaises(MetricsError):
            sharpe_ratio(flat, 12, 0)
        with self.assertRaises(MetricsError):
            sharpe_ratio(NAV, 12, float("nan"))
        with self.assertRaises(MetricsError):
            sharpe_ratio(NAV, 0, 0)
        with self.assertRaises(MetricsError):
            annualized_volatility(NAV, -1)

    def test_incomplete_nav_is_never_zero_return(self):
        rows = [{"status": "COMPLETE", "nav_brl": "100"},
                {"status": "NAV_INCOMPLETO", "nav_brl": None},
                {"status": "COMPLETE", "nav_brl": "101"}]
        self.assertEqual(describe_nav(rows, 12, 0), {"status": "NAV_INCOMPLETO", "observations": 3})

    def test_describe_nav_complete(self):
        rows = [{"status": "COMPLETE", "nav_brl": str(v), "positions_value_brl": str(v / 2), "cash_brl": str(v / 2)}
                for v in NAV]
        out = describe_nav(rows, 12, 0)
        self.assertEqual(out["cumulative_return"], D("0.089"))
        self.assertEqual(out["drawdown"]["max_drawdown"], D("-0.1"))
        self.assertIsNotNone(out["sharpe"])
        self.assertEqual(out["exposure"]["gross_mean"], D("0.5"))
        self.assertIsNone(describe_nav(rows, 12, None)["sharpe"])
        flat = describe_nav([{"status": "COMPLETE", "nav_brl": "100", "positions_value_brl": "0",
                              "cash_brl": "100"}] * 3, 12, 0)
        self.assertIsNone(flat["sharpe"])
        self.assertIn("sharpe_reason", flat)

    def test_turnover(self):
        fills = [{"notional_brl": "1000.00"}, {"notional_brl": "-500.00"}]
        self.assertEqual(turnover(fills, [D(1000), D(2000)]), D("1500") / D("3000"))


class ExposureTests(unittest.TestCase):
    def test_exposure_hand_values(self):
        rows = [{"status": "COMPLETE", "nav_brl": "100", "positions_value_brl": "60", "cash_brl": "40"},
                {"status": "COMPLETE", "nav_brl": "200", "positions_value_brl": "150", "cash_brl": "50"}]
        out = exposure(rows)
        self.assertEqual(out["gross_mean"], D("0.675"))
        self.assertEqual((out["gross_max"], out["cash_min"], out["cash_mean"]), (D("0.75"), D("0.25"), D("0.325")))
        rows[1]["status"] = "NAV_INCOMPLETO"
        with self.assertRaises(MetricsError):
            exposure(rows)


class ChartTests(unittest.TestCase):
    def test_charts_are_deterministic_and_validate_inputs(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from qtre.validation.charts import equity_curve_svg, gross_vs_net_svg, write_charts
        self.assertEqual(equity_curve_svg(NAV), equity_curve_svg(NAV))
        self.assertEqual(equity_curve_svg(NAV).count("<polyline"), 1)
        self.assertEqual(gross_vs_net_svg(NAV, [D(0)] * 5).count("<polyline"), 2)
        with self.assertRaises(MetricsError):
            gross_vs_net_svg(NAV, [D(0)] * 4)
        with self.assertRaises(MetricsError):
            equity_curve_svg([D(1), None])
        with TemporaryDirectory() as tmp:
            files = write_charts(Path(tmp) / "c", NAV)
            self.assertTrue(all(f.read_text().startswith("<svg") for f in files))


if __name__ == "__main__":
    unittest.main()
