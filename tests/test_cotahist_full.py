import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from qtre.data.cotahist import CotahistError
from qtre.data.cotahist_full import iter_full
from tests.test_cotahist import _file, _line


def _read(*lines: str):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.TXT"
        p.write_text(_file(*lines), encoding="latin-1")
        out: list = []
        bars = list(iter_full(p, out))
        return bars, out[0]


class FullReaderTests(unittest.TestCase):
    def test_clean_bar_has_no_flags(self):
        bars, s = _read(_line())
        self.assertEqual(bars[0].flags, ())
        self.assertEqual(bars[0].close, Decimal("10.75"))
        self.assertEqual(s.records, 1)

    def test_anomalies_are_flagged_not_dropped(self):
        bars, s = _read(
            _line(codneg="A1", fatcot="100"),
            _line(codneg="A2", preabe="0"),
            _line(codneg="A3", preabe="2000"),
            _line(codneg="A4", totneg="0", quatot="5"),
            _line(codneg="A1", fatcot="100"),
        )
        self.assertEqual(len(bars), 5)
        self.assertIn("NONSTANDARD_QUOTE_FACTOR", bars[0].flags)
        self.assertEqual(bars[0].quote_factor, 100)
        self.assertIn("TRADED_MISSING_OHLC", bars[1].flags)
        self.assertIsNone(bars[1].open)
        self.assertIn("OHLC_INCONSISTENT", bars[2].flags)
        self.assertIn("QUANTITY_WITHOUT_TRADES", bars[3].flags)
        self.assertIn("DUPLICATE_KEY", bars[4].flags)
        self.assertEqual(s.flag_counts["DUPLICATE_KEY"], 1)

    def test_file_level_integrity_still_enforced(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.TXT"
            p.write_text(_file(_line()).replace("00000000003", "00000000009"), encoding="latin-1")
            with self.assertRaises(CotahistError):
                list(iter_full(p))

    def test_trailer_counting_only_records_is_recorded_not_hidden(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.TXT"
            p.write_text(_file(_line()).replace("00000000003", "00000000001"), encoding="latin-1")
            out: list = []
            list(iter_full(p, out))
            self.assertEqual(out[0].trailer_convention, "data_records_only")


if __name__ == "__main__":
    unittest.main()
