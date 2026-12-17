import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from qtre.data.cotahist import CotahistError
from qtre.data.cotahist_ingest import connect, ingest_file, verify_file
from tests.test_cotahist import _file, _line


class IngestTests(unittest.TestCase):
    def _setup(self, d: str, *lines: str):
        p = Path(d) / "COTAHIST_A2024.TXT"
        p.write_text(_file(*lines), encoding="latin-1")
        return p, connect(Path(d) / "x.sqlite")

    def test_exact_values_and_only_cash_market(self):
        with tempfile.TemporaryDirectory() as d:
            p, conn = self._setup(d, _line(), _line(codneg="OPT1", tpmerc="070"))
            r = ingest_file(conn, p)
            self.assertEqual((r["records_total"], r["records_kept"]), (2, 1))
            row = conn.execute("SELECT ticker, close, volume_brl, volume_shares, quote_factor FROM raw_bars").fetchone()
            self.assertEqual((row[0], Decimal(row[1]), Decimal(row[2]), row[3], row[4]),
                             ("FAKE3", Decimal("10.75"), Decimal("3570.00"), 3400, 1))
            self.assertTrue(verify_file(conn, p)["ok"])

    def test_anomalies_kept_flagged_and_not_rescaled(self):
        with tempfile.TemporaryDirectory() as d:
            p, conn = self._setup(d, _line(fatcot="100"), _line(preabe="0"), _line(fatcot="100"))
            ingest_file(conn, p)
            rows = conn.execute("SELECT open, close, quote_factor, flags FROM raw_bars ORDER BY source_line").fetchall()
            self.assertEqual(len(rows), 3)
            self.assertEqual(Decimal(rows[0][1]), Decimal("10.75"))  # not divided by 100
            self.assertIn("NONSTANDARD_QUOTE_FACTOR", rows[0][3])
            self.assertIsNone(rows[1][0])  # zero price stays missing, never 0
            self.assertIn("DUPLICATE_KEY", rows[2][3])

    def test_reingest_same_bytes_is_noop_different_bytes_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p, conn = self._setup(d, _line())
            ingest_file(conn, p)
            self.assertTrue(ingest_file(conn, p)["skipped"])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM raw_bars").fetchone()[0], 1)
            p.write_text(_file(_line(), _line(codneg="B3")), encoding="latin-1")
            with self.assertRaises(CotahistError):
                ingest_file(conn, p)

    def test_corrupt_file_rolls_back_everything(self):
        with tempfile.TemporaryDirectory() as d:
            p, conn = self._setup(d, _line())
            p.write_text(_file(_line()).replace("00000000003", "00000000009"), encoding="latin-1")
            with self.assertRaises(CotahistError):
                ingest_file(conn, p)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM raw_bars").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ingest_runs").fetchone()[0], 0)

    def test_verify_detects_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            p, conn = self._setup(d, _line())
            ingest_file(conn, p)
            conn.execute("UPDATE raw_bars SET volume_shares = volume_shares + 1")
            self.assertFalse(verify_file(conn, p)["ok"])

    def test_limitations_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            _, conn = self._setup(d, _line())
            text = conn.execute("SELECT value FROM meta WHERE key='limitations'").fetchone()[0]
            self.assertIn("available_at", text)


if __name__ == "__main__":
    unittest.main()
