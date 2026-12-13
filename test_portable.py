import csv
from hashlib import sha256
import io
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from release_candidate import ROOT, SOURCES, archive


class Portable(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def test_allowlist_checksums_and_replay(self):
        with ZipFile(io.BytesIO(archive())) as z:
            names = set(SOURCES) - {"PORTABLE.md"} | {"README.md", "reference-run/trades.csv"}
            self.assertEqual(sorted(z.namelist()), sorted(names | {"SHA256SUMS"}))
            sums = z.read("SHA256SUMS").decode("ascii").splitlines()
            self.assertEqual(sums, [sha256(z.read(n)).hexdigest()+"  "+n for n in sorted(names)])
            rows = list(csv.DictReader(z.read("reference-run/trades.csv").decode().splitlines()))
            self.assertEqual(len(rows), 16)
            self.assertEqual({r["dataset"] for r in rows}, {"controlled", "flat"})
            self.assertEqual({r["engine"] for r in rows}, {"Heatwave"})
            z.extractall(self.directory)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        args = [sys.executable, "-B", "-S", "demo.py", "--export", "sample"]
        result = subprocess.run(args, cwd=self.directory, text=True, capture_output=True, env=env, check=True)
        self.assertIn("PASS 16", result.stdout)
        self.assertIn("controlled cut 2/3 counted A,B,C winners A,C", result.stdout)
        self.assertIn("flat extended 0/4", result.stdout)
        self.assertEqual(subprocess.run(args, cwd=self.directory, capture_output=True, env=env).returncode, 2)

    def test_portability_and_provenance(self):
        root = self.directory
        (root / "reference-run").mkdir()
        ledger = "reference-run/trades.csv"
        for name in (*SOURCES, ledger):
            data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            (root / name).write_bytes(data.replace(b"\n", b"\r\n"))
        (root / "unrelated.txt").write_text("must be ignored")
        self.assertEqual(archive(), archive(root))
        for name in (ledger, "controlled.csv"):
            original = (root / name).read_bytes()
            (root / name).write_bytes(original.replace(b"2025-01-02", b"2025-01-03"))
            with self.assertRaises(ValueError):
                archive(root)
            (root / name).write_bytes(original)

    def test_rejects_modified_zip_and_overwrite(self):
        path = self.directory / "demo.zip"
        def cli(flag):
            return subprocess.run([sys.executable, "-B", str(ROOT / "release_candidate.py"), flag, str(path)],
                                  capture_output=True).returncode
        self.assertEqual(cli("--build"), 0)
        self.assertEqual(cli("--verify"), 0)
        path.write_bytes(path.read_bytes() + b"extra")
        self.assertEqual(cli("--verify"), 1)
        self.assertEqual(cli("--build"), 2)
        self.assertTrue(path.read_bytes().endswith(b"extra"))
