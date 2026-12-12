import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_bundle import check, contract
from check_ledger import COLUMNS, REFERENCE


class BundleTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.csv = Path(tmp.name) / "candidate.csv"
        self.meta = Path(tmp.name) / "inputs.json"
        with REFERENCE.open(encoding="utf8", newline="") as src:
            self.rows = [dict(r, engine="Example") for r in csv.DictReader(src)
                         if r["engine"] == "Heatwave" and r["dataset"] in {"controlled", "flat"}]
        self.write()

    def write(self):
        with self.csv.open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(self.rows)
        self.data = contract(self.csv.read_bytes(), "Example")
        self.meta.write_text(json.dumps(self.data), encoding="utf8")

    def run_check(self):
        return check(self.csv, self.meta, "Example")

    def test_bound(self):
        self.assertTrue(self.run_check()["passed"])
        self.csv.write_bytes(self.csv.read_bytes() + b"\n")
        self.assertRaises(ValueError, self.run_check)

    def test_policy(self):
        for k,v in [("flat_is_win", 0), ("liquidate_at_end", True), ("controlled_sha256", "0"*64),
                    ("cutoffs", {}), ("rules", {}), ("signals", {})]:
            self.meta.write_text(json.dumps(dict(self.data, **{k:v})), encoding="utf8")
            self.assertRaises(ValueError, self.run_check)
        self.meta.write_text('{"flat_price":100,' + json.dumps(self.data)[1:], encoding="utf8")
        self.assertRaises(ValueError, self.run_check)

    def test_extra_engine(self):
        self.rows.append(dict(self.rows[0], engine="Other"))
        self.write()
        self.assertRaises(ValueError, self.run_check)

    def test_rehashed_wrong_price(self):
        self.rows[0]["entry"] = "123456"
        self.write()
        report = self.run_check()
        self.assertFalse(report["passed"])
        self.assertIn("entry", report["first_difference"]["fields"])
