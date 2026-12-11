import unittest
from datetime import date, datetime, timezone

from qtre.panel import market


def payload(closes, start=date(2024, 1, 2)):
    stamps = [int(datetime(start.year, start.month, start.day, 15, tzinfo=timezone.utc).timestamp()) + 86400 * i
              for i in range(len(closes))]
    return {"chart": {"result": [{"meta": {"gmtoffset": 0, "longName": "X"}, "timestamp": stamps,
            "indicators": {"quote": [{"close": closes, "volume": [100] * len(closes)}]}}]}}


def payload_on(days, closes):
    stamps = [int(datetime(d.year, d.month, d.day, 15, tzinfo=timezone.utc).timestamp()) for d in days]
    return {"chart": {"result": [{"meta": {"gmtoffset": 0, "longName": "X"}, "timestamp": stamps,
            "indicators": {"quote": [{"close": closes, "volume": [100] * len(closes)}]}}]}}


D2 = [date(2024, 1, 2), date(2024, 2, 2)]
D3 = D2 + [date(2024, 2, 5)]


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

    def test_returns_base_dates_match_returns(self):
        rows = [(date(2024, 1, 2), 100.0, 0), (date(2024, 2, 2), 110.0, 0)]
        base = market.returns_base(rows)
        ret = market.returns(rows)
        self.assertEqual(base["1M"], "2024-01-02")
        self.assertAlmostEqual(ret["1M"], 0.10)
        for k in ("3M", "1Y", "3Y", "5Y"):
            self.assertIsNone(base[k])
            self.assertIsNone(ret[k])
        self.assertEqual(set(base), set(ret))

    def test_total_return_uses_adjclose_and_requires_same_last_date(self):
        # preço 100 -> 110 (+10%); ajustado 90 -> 110 (+22,222...%): provento reinvestido
        pl = payload_on(D2, [100.0, 110.0])
        pl["chart"]["result"][0]["indicators"]["adjclose"] = [{"adjclose": [90.0, 110.0]}]
        _, rows = market.parse_chart(pl)
        tot = market.returns_total(rows, market.parse_adjusted(pl))
        self.assertAlmostEqual(tot["1M"], 110.0 / 90.0 - 1)
        self.assertIsNone(tot["1Y"])
        self.assertAlmostEqual(market.returns(rows)["1M"], 0.10)
        # sem adjclose => nenhum retorno total
        self.assertTrue(all(v is None for v in market.returns_total(rows, None).values()))
        # adjclose ausente no último dia => séries terminam em datas diferentes => tudo None
        pl3 = payload_on(D3, [100.0, 110.0, 120.0])
        pl3["chart"]["result"][0]["indicators"]["adjclose"] = [{"adjclose": [90.0, 95.0, None]}]
        _, rows3 = market.parse_chart(pl3)
        adj3 = market.parse_adjusted(pl3)
        self.assertEqual([d for d, _, _ in adj3], D2)
        self.assertTrue(all(v is None for v in market.returns_total(rows3, adj3).values()))

    def test_benchmark_same_dates_and_mismatch_is_none(self):
        _, rows = market.parse_chart(payload_on(D2, [100.0, 110.0]))
        bench = market.benchmark_returns(rows, payload_on(D2, [1000.0, 1050.0]))
        self.assertEqual(bench["symbol"], "^BVSP")
        self.assertAlmostEqual(bench["returns"]["1M"], 0.05)
        self.assertIsNone(bench["returns"]["1Y"])
        # última data diferente => sem benchmark (sem forward-fill)
        self.assertIsNone(market.benchmark_returns(rows, payload_on(D3, [1000.0, 1050.0, 1100.0])))
        self.assertIsNone(market.benchmark_returns(rows, None))
        self.assertIsNone(market.benchmark_returns(rows, {"chart": {}}))

    def test_get_panel_benchmark_failure_does_not_break_panel(self):
        market._cache.clear()

        def boom():
            raise market.PanelError("x", 502)

        panel = market.get_panel("BPAC11", fetcher=lambda s: payload_on(D2, [100.0, 110.0]),
                                 fundamentals_fetcher=lambda s: None, benchmark_fetcher=boom)
        self.assertIsNone(panel["benchmark"])
        self.assertAlmostEqual(panel["returns"]["1M"], 0.10)
        market._cache.clear()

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
