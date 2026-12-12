"""Compare a contributor's public-fixture trade ledger without broker dependencies."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys

REFERENCE = Path(__file__).parent / "reference-run" / "trades.csv"
COLUMNS = "dataset window end engine trade signal future_bars status entry exit pnl_pct counted".split()
PROFILES = ("Heatwave", "Backtesting.py", "Backtesting.py finalize", "Backtrader")


def number(text):
    value = Decimal(text)
    if not value.is_finite() or abs(value) > 10**10:
        raise ValueError("expected finite fixture value")
    return value


def read(path, engine):
    rows = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        csv_rows = csv.DictReader(stream, strict=True)
        if sorted(csv_rows.fieldnames or []) != sorted(COLUMNS):
            raise ValueError("use the trades.csv header")
        for line, row in enumerate(csv_rows, start=2):
            if None in row or None in row.values():
                raise ValueError(f"line {line} has the wrong column count")
            if row["engine"] != engine:
                continue
            key = row["dataset"], row["window"], row["trade"]
            if key in rows:
                raise ValueError(f"duplicate trade on line {line}")
            if row["counted"] not in ("True", "False"):
                raise ValueError(f"invalid counted flag on line {line}")
            counted = row["counted"] == "True"
            statuses = ("closed", "time_exit", "take_profit") if counted else ("open", "censored")
            if row["status"] not in statuses or any(bool(row[k]) != counted for k in ("exit", "pnl_pct")):
                raise ValueError(f"inconsistent close fields on line {line}")
            for k in ("entry", "exit", "pnl_pct"):
                row[k] = number(row[k]) if row[k] else None
            if row["entry"] is None:
                raise ValueError(f"missing entry on line {line}")
            row["counted"] = counted
            rows[key] = row
    if not rows:
        raise ValueError("no rows for selected engine")
    return rows


def score(rows, group, include_flat):
    closed = {k[2]: v["pnl_pct"] for k, v in rows.items() if k[:2] == group and v["counted"]}
    winners = sorted(t for t, p in closed.items() if p > 0 or (include_flat and p == 0))
    return {"included": sorted(closed), "winners": winners, "wins": len(winners), "counted": len(closed)}


def compare(path, engine, reference="Heatwave", flat=False, synthetic=False):
    actual = read(path, engine)
    expected = read(REFERENCE, reference)
    if synthetic:
        expected = {k: row for k, row in expected.items() if k[0] in {"controlled", "flat"}}
        if len(expected) != 16 or len({k[:2] for k in expected}) != 4:
            raise ValueError("incomplete synthetic reference")
    errors = []
    for key in sorted(expected.keys() - actual.keys()):
        errors.append(["missing", *key])
    for key in sorted(actual.keys() - expected.keys()):
        errors.append(["unexpected", *key])
    for key in sorted(expected.keys() & actual.keys()):
        a, b = actual[key], expected[key]
        for col in ("end", "signal", "future_bars", "counted"):
            if a[col] != b[col]:
                errors.append([col, *key])
        for col, tolerance in [("entry", "0.0001"), ("exit", "0.0001"), ("pnl_pct", "0.0051")]:
            x, y = a[col], b[col]
            if x is None or y is None:
                ok = x is y
            else:
                ok = abs(x - y) <= Decimal(tolerance)
                if col == "pnl_pct":
                    ok = ok and (x > 0, x == 0) == (y > 0, y == 0)
            if not ok:
                errors.append([col, *key])
    windows = []
    for group in sorted({k[:2] for k in expected}):
        a = score(actual, group, flat)
        b = score(expected, group, reference == "Backtrader")
        for field in ("winners", "included"):
            if a[field] != b[field]:
                errors.append([field, *group])
        windows.append({"dataset": group[0], "window": group[1], "expected": b, "actual": a})
    # Show the earliest affected reference trade including membership-only differences.
    first = None
    by_trade = {}
    for error in errors:
        if len(error) == 4:
            by_trade.setdefault(tuple(error[1:]), []).append(error[0])
    for key, row in expected.items():
        received = actual.get(key)
        fields = by_trade.get(key, [])
        if received:
            a = received["counted"] and (received["pnl_pct"] > 0 or (flat and received["pnl_pct"] == 0))
            b = row["counted"] and (row["pnl_pct"] > 0 or (reference == "Backtrader" and row["pnl_pct"] == 0))
            if a != b:
                fields.append("win")
        if fields:
            first = {"dataset": key[0], "window": key[1], "trade": key[2], "fields": fields,
                     "end": row["end"], "expected_counted": row["counted"],
                     "actual_counted": received["counted"] if received else None}
            break
    if errors and not first:
        first = {"fields": ["unexpected"]}
    return {"schema": "trade-ledger.v1", "scope": "synthetic" if synthetic else "all",
            "first_difference": first, "engine": engine, "reference": reference,
            "flat_counts_as_win": flat, "rows": len(actual), "windows": windows,
            "differences": errors, "passed": not errors}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--engine", required=True, help="Exact value of the engine column")
    p.add_argument("--reference", choices=PROFILES, default="Heatwave")
    p.add_argument("--flat-is-win", action="store_true")
    p.add_argument("--synthetic", action="store_true", help="Require precisely the 16 controlled and flat rows")
    args = p.parse_args()
    try:
        report = compare(args.csv, args.engine, args.reference, args.flat_is_win, args.synthetic)
    except (OSError, csv.Error, ValueError, InvalidOperation) as exc:
        p.error(str(exc))
    print(json.dumps(report, indent=2))
    return int(not report["passed"])


if __name__ == "__main__":
    sys.exit(main())
