"""Check denominator membership in two open-source brokers and optional native Heatwave."""
import argparse
import csv
import hashlib
import json
import math
import sys
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from backtesting.test import GOOG

from backtrader_adapter import run_backtrader
from engines import run_backtesting, run_heatwave
from settings import ENTRIES
from bar_replay import replay

HERE = Path(__file__).resolve().parent
WINDOWS = {"early_cut": 16, "cut": 17, "extended": 20}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(f"Conformance error: {detail}")


def compare_fills(label, actual, expected):
    require(actual.keys() == expected.keys(), f"{label}: trade IDs")
    for trade, (status, entry, exit_price, pnl) in actual.items():
        ref = expected[trade]
        require((status in ("open", "censored")) == (ref["pnl"] is None), f"{label}/{trade}: status {status}")
        for field, value, tolerance in (("entry", entry, 0.0001), ("exit", exit_price, 0.0001),
                                        ("pnl", pnl, 0.0051)):
            target = ref[field]
            same = (value is None and target is None) or (
                value is not None and target is not None and math.isclose(value, target, abs_tol=tolerance, rel_tol=0))
            require(same, f"{label}/{trade}: {field} expected {target}, received {value}")


def recorded(reference):
    rows = {tag: (r["status"], r["entry"], r["exit"], r["pnl"]) for tag, r in reference.items()}
    closed = [r["pnl"] for r in reference.values() if r["pnl"] is not None]
    wins = sum(value > 0 for value in closed)
    return rows, dict(wins=wins, denominator=len(closed), win_rate_pct=100 * wins / len(closed))


def write_effects(output, totals):
    """Write one directly comparable numerator/denominator change per row."""
    effects = []
    for base in totals:
        if base["engine"] == "Backtesting.py":
            other = next(r for r in totals if r["dataset"] == base["dataset"]
                         and r["window"] == base["window"] and r["engine"] == "Backtesting.py finalize")
            rule = "close open positions at cutoff"
            wins_before = base["native_wins"]
        elif base["engine"] == "Backtrader":
            other = base
            rule = "count breakeven as a win"
            wins_before = base["strict_wins"]
        else:
            continue
        wins_after = other["native_wins"]
        before, after = base["denominator"], other["denominator"]
        effects.append(dict(dataset=base["dataset"], window=base["window"], rule=rule,
                            wins_before=wins_before, wins_after=wins_after, delta_wins=wins_after-wins_before,
                            counted_before=before, counted_after=after, delta_counted=after-before,
                            added_trades=",".join(sorted(set(other["included"]) - set(base["included"]))),
                            delta_percentage_points=round(100 * (wins_after / after - wins_before / before), 2)))
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(effects[0]))
        writer.writeheader()
        writer.writerows(effects)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heatwave", type=Path, help="Authorized checkout of the pinned Heatwave sources")
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    data = (HERE / "observed.json").read_bytes().replace(b"\r\n", b"\n")
    require(digest(data) == manifest["observed_sha256"], "recorded reference checksum")
    observed = json.loads(data)
    versions = {name: version(name) for name in ("backtrader", "backtesting", "pandas", "numpy", "bokeh")}
    require(versions["backtrader"] == "1.9.78.123" and versions["backtesting"] == "0.6.5", "broker versions")
    if args.heatwave:
        for name, checksum in manifest["source_fingerprints"].items():
            actual = (args.heatwave / name).read_text(encoding="utf-8").encode()
            require(digest(actual) == checksum, f"Heatwave source {name}")
        sys.path.insert(0, str(args.heatwave.resolve()))

    controlled = pd.read_csv(HERE / "controlled.csv", index_col="Date", parse_dates=True)
    flat = controlled.copy()
    flat[["Open", "High", "Low", "Close"]] = 100.0
    totals, ledger = [], []
    for dataset, full in [("controlled", controlled), ("GOOG", GOOG.iloc[:21]), ("flat", flat)]:
        require(digest(full.to_csv(lineterminator="\n").encode()) == manifest["ohlc_fingerprints"][dataset],
                f"{dataset}: OHLC hash")
        for window, reference in observed[dataset].items():
            last = WINDOWS[window]
            frame = full.iloc[:last + 1]
            baseline = run_heatwave(frame) if args.heatwave else recorded(reference["heatwave"])
            engines = [
                ("Heatwave", baseline, "heatwave"),
                ("Bar replay", replay(full, last), "heatwave"),
                ("Backtesting.py", run_backtesting(frame, False), "heatwave"),
                ("Backtrader", run_backtrader(frame), "heatwave"),
                ("Backtesting.py finalize", run_backtesting(frame, True), "finalize"),
            ]
            for engine, (fills, stats), profile in engines:
                label = f"{dataset}/{window}/{engine}"
                compare_fills(label, fills, reference[profile])
                closed = [tag for tag, (_, _, _, pnl) in fills.items() if pnl is not None]
                wins = sum(fills[tag][3] > 0 for tag in closed)
                ties = sum(fills[tag][3] == 0 for tag in closed)
                require(stats["denominator"] == len(closed), f"{label}: native denominator")
                require(stats["wins"] == wins + (ties if engine == "Backtrader" else 0), f"{label}: native wins")
                require(math.isclose(100 * stats["wins"] / len(closed), stats["win_rate_pct"], abs_tol=0.01),
                        f"{label}: native win rate")
                totals.append(dict(dataset=dataset, window=window, engine=engine, included=sorted(closed),
                                   denominator=len(closed), strict_wins=wins, breakeven=ties,
                                   native_wins=stats["wins"], native_win_pct=round(stats["win_rate_pct"], 2)))
                for idx, tag in ENTRIES.items():
                    status, entry, exit_price, pnl = fills[tag]
                    ledger.append(dict(dataset=dataset, window=window, end=frame.index[-1].date().isoformat(),
                                       engine=engine, trade=tag, signal=frame.index[idx].date().isoformat(),
                                       future_bars=last-idx, status=status, entry=entry, exit=exit_price,
                                       pnl_pct=None if pnl is None else round(pnl, 4), counted=pnl is not None))
                print(f"{label}: included={','.join(sorted(closed))} wins={stats['wins']}/{len(closed)}")

    args.out.mkdir(parents=True, exist_ok=True)
    report = {"heatwave_mode": "live" if args.heatwave else "recorded", "versions": versions,
              "heatwave_commit": manifest["heatwave_commit"], "totals": totals}
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    write_effects(args.out / "effects.csv", totals)
    with (args.out / "trades.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(ledger[0]))
        writer.writeheader()
        writer.writerows(ledger)
    print(f"PASS: {len(totals)} comparisons, {len(ledger)} trade observations; Heatwave={report['heatwave_mode']}")


if __name__ == "__main__":
    main()
