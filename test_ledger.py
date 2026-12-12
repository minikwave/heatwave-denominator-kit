import csv
from pathlib import Path
import tempfile
import unittest

from check_ledger import COLUMNS, PROFILES, REFERENCE, compare


class LedgerTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "ledger.csv"
        with REFERENCE.open(encoding="utf-8", newline="") as f:
            self.rows = [dict(row, engine="Example") for row in csv.DictReader(f) if row["engine"] == "Heatwave"]

    def run_check(self):
        with self.path.open("w", encoding="utf-8", newline="") as f:
            out = csv.DictWriter(f, fieldnames=COLUMNS)
            out.writeheader()
            out.writerows(self.rows)
        return compare(self.path, "Example")

    def test_profiles(self):
        for profile in PROFILES:
            result = compare(REFERENCE, profile, profile, profile == "Backtrader")
            self.assertEqual(result["differences"], [])
            self.assertEqual((result["rows"], len(result["windows"])), (28, 7))
        self.assertTrue(compare(REFERENCE, "Backtesting.py")["passed"])

    def test_cutoff_and_flat_rules(self):
        for engine, reason in [("Backtesting.py finalize", "included"), ("Backtrader", "winners")]:
            result = compare(REFERENCE, engine, flat=engine == "Backtrader")
            self.assertTrue(any(x[0] == reason for x in result["differences"]))

    def test_equal_count_but_different_ids(self):
        self.rows[0]["trade"] = "X"
        result = self.run_check()
        self.assertFalse(result["passed"])
        self.assertTrue(all(w["actual"]["wins"] == w["expected"]["wins"] and
                            w["actual"]["counted"] == w["expected"]["counted"] for w in result["windows"]))

    def test_missing(self):
        self.rows.pop()
        self.assertFalse(self.run_check()["passed"])

    def test_duplicate(self):
        self.rows.append(self.rows[0])
        with self.assertRaises(ValueError):
            self.run_check()

    def test_cutoff(self):
        self.rows[0]["end"] = "2000-01-01"
        self.assertFalse(self.run_check()["passed"])

    def test_inconsistent_or_nonfinite(self):
        for column, value in [("counted", "False"), ("status", "open"), ("pnl_pct", "NaN"), ("entry", "")]:
            saved = self.rows[0][column]
            self.rows[0][column] = value
            with self.assertRaises(ValueError):
                self.run_check()
            self.rows[0][column] = saved

    def test_zero_cannot_be_rounded_into_a_win(self):
        next(row for row in self.rows if row["dataset"] == "flat")["pnl_pct"] = "0.0001"
        self.assertFalse(self.run_check()["passed"])


if __name__ == "__main__":
    unittest.main()
