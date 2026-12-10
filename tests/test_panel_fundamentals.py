import unittest
from datetime import datetime, timezone

from qtre.panel import fundamentals as f, market

NOW = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
PAYLOAD = {"results": [{
    "longName": "Petroleo X", "marketCap": 565_228_111_655, "priceEarnings": 3.80177, "earningsPerShare": 10.8948,
    "summaryProfile": {"sectorDisp": "Energia", "cnpj": "33000167000101", "fullTimeEmployees": 41778},
    "financialData": {"totalDebt": 362_505e6, "totalCash": 62_636e6, "ebitda": 289_816e6, "returnOnEquity": 0.27822778,
                      "grossMargins": float("nan"), "debtToEquity": None},
    "defaultKeyStatistics": {"yield": 0.1175, "mostRecentQuarter": "2026-09-30"}}]}


class FundamentalsTests(unittest.TestCase):
    def setUp(self):
        f._cache.clear()
        market._cache.clear()

    def groups(self, data):
        return {g["title"]: dict(g["items"]) for g in data["groups"]}

    def test_exact_formatting_and_missing_as_dash(self):
        data = f.parse_brapi(PAYLOAD, NOW)
        g = self.groups(data)
        self.assertEqual(g["Valuation"]["P/L"], "3,80")
        self.assertEqual(g["Valuation"]["D.Y"], "11,75%")
        self.assertEqual(g["Valuation"]["Valor de mercado"], "R$ 565,23 bi")
        self.assertEqual(g["Rentabilidade"]["ROE"], "27,82%")
        self.assertEqual(g["Empresa"]["Funcionários"], "41.778")
        self.assertEqual(g["Endividamento"]["Dív. Bruta/PL"], "-")      # None -> "-", nunca 0
        self.assertNotIn("Eficiência", g)                               # só NaN -> grupo omitido
        self.assertEqual(f._pct(float("nan")), "-")
        self.assertEqual(f._pct(float("inf")), "-")
        self.assertEqual(f._pct(True), "-")
        # (362,505 - 62,636) / 289,816 = 1,03472...
        self.assertEqual(g["Endividamento"]["Dív. Líquida/EBITDA"], "1,03")
        self.assertEqual(data["origin"], "brapi")
        self.assertEqual(data["captured_at"], "2026-12-10T12:00:00+00:00")

    def test_empty_groups_dropped_and_no_data_is_none(self):
        data = f.parse_brapi(PAYLOAD, NOW)
        self.assertNotIn("Crescimento", self.groups(data))
        for bad in ({}, {"results": []}, {"results": [None]}, {"results": [{}]}, {"error": True}):
            self.assertIsNone(f.parse_brapi(bad, NOW))

    def test_net_debt_requires_positive_ebitda(self):
        self.assertEqual(f._net_debt_ebitda({"totalDebt": 1, "totalCash": 0, "ebitda": 0}), "-")
        self.assertEqual(f._net_debt_ebitda({"totalDebt": 1, "totalCash": 0}), "-")

    def test_fetch_failure_does_not_break_panel_and_falls_back(self):
        def boom(_):
            raise RuntimeError("down")
        self.assertIsNone(f.get_fundamentals("PETR4", boom, lambda: NOW))
        closes = [50 + i * 0.1 for i in range(300)]
        pl = {"chart": {"result": [{"meta": {"gmtoffset": 0}, "timestamp": list(range(86400, 86400 * 301, 86400)),
              "indicators": {"quote": [{"close": closes, "volume": [1] * 300}]}}]}}
        panel = market.get_panel("BPAC11", fetcher=lambda s: pl, fundamentals_fetcher=boom)
        self.assertEqual(panel["fundamentals"]["origin"], "manual")     # arquivo local
        market._cache.clear()
        panel = market.get_panel("PETR4", fetcher=lambda s: pl, fundamentals_fetcher=boom)
        self.assertIsNone(panel["fundamentals"])

    def test_cache_avoids_second_call(self):
        calls = []
        fetch = lambda s: (calls.append(s), PAYLOAD)[1]
        f.get_fundamentals("PETR4", fetch, lambda: NOW)
        f.get_fundamentals("PETR4", fetch, lambda: NOW)
        self.assertEqual(calls, ["PETR4"])

    def test_token_sent_as_header_only_when_set(self):
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"{}"

        def opener(req, timeout):
            seen["auth"] = req.get_header("Authorization")
            seen["url"] = req.full_url
            return Resp()
        f.fetch_brapi("PETR4", opener, token="abc")
        self.assertEqual(seen["auth"], "Bearer abc")
        self.assertNotIn("abc", seen["url"])
        f.fetch_brapi("PETR4", opener, token="")
        self.assertIsNone(seen["auth"])


if __name__ == "__main__":
    unittest.main()
