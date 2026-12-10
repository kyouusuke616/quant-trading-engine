import unittest
from datetime import date, datetime, timezone

from qtre.panel import market


def payload(closes, start=date(2024, 1, 2)):
    stamps = [int(datetime(start.year, start.month, start.day, 15, tzinfo=timezone.utc).timestamp()) + 86400 * i
              for i in range(len(closes))]
    return {"chart": {"result": [{"meta": {"gmtoffset": 0, "longName": "X"}, "timestamp": stamps,
            "indicators": {"quote": [{"close": closes, "volume": [100] * len(closes)}]}}]}}


class PanelTests(unittest.TestCase):
    def test_symbol_validation(self):
        self.assertEqual(market.normalize_symbol(" bpac11.sa "), "BPAC11")
        for bad in ("", "../etc", "AB", "PETR4;rm", "TOOLONGX"):
            with self.assertRaises(market.PanelError):
                market.normalize_symbol(bad)

    def test_missing_close_dropped_not_filled(self):
        _, rows = market.parse_chart(payload([10.0, None, 12.0]))
        self.assertEqual([c for _, c, _ in rows], [10.0, 12.0])

    def test_candles_ohlc_exact_and_invalid_dropped(self):
        pl = payload([10.0, 11.0, 12.0])
        q = pl["chart"]["result"][0]["indicators"]["quote"][0]
        q.update(open=[9.0, None, 11.5], high=[10.5, 12.0, 12.5], low=[8.5, 10.0, 11.0])
        c = market.parse_candles(pl)
        self.assertEqual(len(c), 2)
        self.assertEqual(c[0][1:], [9.0, 10.5, 8.5, 10.0, 100.0])
        self.assertEqual(c[1][1:5], [11.5, 12.5, 11.0, 12.0])
        self.assertEqual(market.parse_candles({}), [])

    def test_period_return_exact_and_no_extrapolation(self):
        rows = [(date(2024, 1, 2), 100.0, 0), (date(2024, 2, 2), 110.0, 0)]
        self.assertAlmostEqual(market.period_return(rows, date(2024, 1, 2)), 0.10)
        self.assertIsNone(market.period_return(rows, date(2023, 12, 31)))

    def test_rsi_extremes(self):
        self.assertEqual(market.rsi([float(i) for i in range(30)]), 100.0)
        self.assertLess(market.rsi([float(30 - i) for i in range(30)]), 1e-9)

    def test_signal_labels(self):
        self.assertEqual(market.technical_signal([float(i) for i in range(1, 260)])["label"], "Viés de alta")
        self.assertEqual(market.technical_signal([float(i) for i in range(260, 1, -1)])["label"], "Viés de baixa")

    def test_build_panel_uses_fetcher_and_fundamentals(self):
        market._cache.clear()
        closes = [50 + i * 0.1 for i in range(300)]
        panel = market.get_panel("bpac11", fetcher=lambda s: payload(closes), fundamentals_fetcher=lambda s: {})
        self.assertEqual(panel["symbol"], "BPAC11")
        self.assertIsNotNone(panel["fundamentals"])
        self.assertAlmostEqual(panel["price"], closes[-1])


if __name__ == "__main__":
    unittest.main()
