"""Offline check of synthetic inputs and trade membership. No engine imports."""
import argparse
import csv
from decimal import InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from check_ledger import compare
from settings import BARRIER, ENTRIES, HORIZON


def contract(data, engine):
    prices = Path(__file__).with_name("controlled.csv").read_bytes().replace(b"\r\n", b"\n")
    return {
        "schema": "denominator-inputs.v1", "scope": "synthetic", "engine": engine,
        "controlled_sha256": sha256(prices).hexdigest(), "flat_price": 100,
        "ledger_sha256": sha256(data).hexdigest(),
        "rules": {"max_holding_bars": HORIZON, "fee_bps": 0, "slippage_bps": 0,
                  "stop_pct": BARRIER, "take_profit_pct": BARRIER},
        "cutoffs": {"early_cut": 16, "cut": 17, "extended": 20},
        "signals": {value: key for key, value in ENTRIES.items()},
        "flat_is_win": False, "liquidate_at_end": False,
    }


def unique(pairs):
    data = dict(pairs)
    if len(pairs) != len(data):
        raise ValueError("duplicate field")
    return data


def bounded(path, limit):
    with Path(path).open("rb") as src:
        data = src.read(limit+1)
    if len(data) > limit:
        raise ValueError("too large")
    return data


def check(ledger, receipt, engine):
    data = bounded(ledger, 65536)
    doc = json.loads(bounded(receipt, 8192).decode("utf-8"), object_pairs_hook=unique)
    expected = contract(data, engine)
    if json.dumps(doc, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("input mismatch")
    # Validate the exact bytes we hashed. No unrelated rows or hidden engine profiles.
    rows = list(csv.DictReader(data.decode("utf-8-sig").splitlines(), strict=True))
    if len(rows) != 16 or any(r.get("engine") != engine for r in rows):
        raise ValueError("expected one engine")
    with TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "input.csv"
        snapshot.write_bytes(data)
        return compare(snapshot, engine, synthetic=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("receipt", type=Path)
    p.add_argument("--engine", default="Native")
    args = p.parse_args()
    try:
        report = check(args.ledger, args.receipt, args.engine)
    except (OSError, ValueError, csv.Error, InvalidOperation, RecursionError):
        print("Input, policy or ledger invalid. Check both files and the selected engine.", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(not report["passed"])


if __name__ == "__main__":
    sys.exit(main())
