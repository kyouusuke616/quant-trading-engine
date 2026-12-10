import tempfile
import unittest
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from qtre.data.cotahist import CotahistError, parse_bar, parse_lines, read_cotahist


def _line(**over: str) -> str:
    v = dict(
        tipreg="01", data="20240102", codbdi="02", codneg="FAKE3", tpmerc="010",
        nomres="FAKE SA", especi="ON", prazot="", modref="R$", preabe="1000", premax="1100",
        premin="990", premed="1050", preult="1075", preofc="1070", preofv="1080",
        totneg="12", quatot="3400", voltot="357000", preexe="0", indopc="0",
        datven="99991231", fatcot="1", ptoexe="0", codisi="BRFAKE000001", dismes="123",
    )
    v.update(over)
    widths = dict(tipreg=2, data=8, codbdi=2, codneg=12, tpmerc=3, nomres=12, especi=10,
                  prazot=3, modref=4, preabe=13, premax=13, premin=13, premed=13, preult=13,
                  preofc=13, preofv=13, totneg=5, quatot=18, voltot=18, preexe=13, indopc=1,
                  datven=8, fatcot=7, ptoexe=13, codisi=12, dismes=3)
    text_fields = {"codbdi", "codneg", "tpmerc", "nomres", "especi", "prazot", "modref", "indopc", "codisi", "tipreg", "data", "datven"}
    out = ""
    for k, w in widths.items():
        out += v[k].ljust(w) if k in text_fields else v[k].zfill(w)
    assert len(out) == 245
    return out


def _file(*bars: str) -> str:
    header = ("00" + "COTAHIST.2024".ljust(13) + "BOVESPA".ljust(8) + "20241230").ljust(245)
    count = len(bars) + 2
    trailer = ("99" + "COTAHIST.2024".ljust(13) + "BOVESPA".ljust(8) + "20241230" + str(count).zfill(11)).ljust(245)
    return "\n".join([header, *bars, trailer]) + "\n"


class CotahistTests(unittest.TestCase):
    def test_exact_values(self):
        bar = parse_bar(_line(), 2)
        self.assertEqual(bar.session, date(2024, 1, 2))
        self.assertEqual((bar.open, bar.high, bar.low, bar.close), (Decimal("10.00"), Decimal("11.00"), Decimal("9.90"), Decimal("10.75")))
        self.assertEqual(bar.volume_brl, Decimal("3570.00"))
        self.assertEqual((bar.volume_shares, bar.trades, bar.ticker, bar.isin), (3400, 12, "FAKE3", "BRFAKE000001"))

    def test_zero_price_is_missing_not_zero(self):
        bar = parse_bar(_line(preabe="0", premax="0", premin="0", premed="0", preult="0", totneg="0", quatot="0", voltot="0"), 2)
        self.assertIsNone(bar.open)
        self.assertIsNone(bar.close)
        self.assertEqual(bar.trades, 0)

    def test_inconsistent_ohlc_rejected(self):
        with self.assertRaises(CotahistError):
            parse_bar(_line(premax="900"), 2)

    def test_traded_bar_missing_price_rejected(self):
        with self.assertRaises(CotahistError):
            parse_bar(_line(preabe="0"), 2)

    def test_bad_width_and_factor(self):
        with self.assertRaises(CotahistError):
            parse_bar(_line()[:-1], 2)
        with self.assertRaises(CotahistError):
            parse_bar(_line(fatcot="7"), 2)

    def test_trailer_and_duplicates(self):
        header, bars = parse_lines(iter(_file(_line()).splitlines()))
        self.assertEqual(len(bars), 1)
        self.assertEqual(header.generated_on, date(2024, 12, 30))
        with self.assertRaises(CotahistError):
            parse_lines(iter(_file(_line(), _line()).splitlines()))
        with self.assertRaises(CotahistError):
            parse_lines(iter(_file(_line()).splitlines()[:-1]))  # truncated

    def test_zip_and_hash_are_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.zip"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("COTAHIST_A2024.TXT", _file(_line()).encode("latin-1"))
            a, b = read_cotahist(p), read_cotahist(p)
            self.assertEqual(a.sha256, b.sha256)
            self.assertEqual(a.bars[0].ticker, "FAKE3")


if __name__ == "__main__":
    unittest.main()
