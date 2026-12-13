"""Independently compute the four synthetic windows with the public bar model."""
import argparse
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bar_replay import settle
from check_bundle import check, contract
from check_ledger import COLUMNS
from settings import ENTRIES


def compute():
    with Path(__file__).with_name("controlled.csv").open(encoding="utf-8", newline="") as src:
        prices = list(csv.DictReader(src))
    bars = [(float(p["Low"]), float(p["High"]), float(p["Close"])) for p in prices]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for dataset, window, end in [("controlled", "early_cut", 16), ("controlled", "cut", 17),
                                 ("controlled", "extended", 20), ("flat", "extended", 20)]:
        prefix = bars[:end+1] if dataset == "controlled" else [(100., 100., 100.)] * (end+1)
        for signal, trade in ENTRIES.items():
            status, entry, exit_price, pnl = settle(prefix, signal)
            writer.writerow([dataset, window, prices[end]["Date"], "Bar replay", trade,
                             prices[signal]["Date"], end-signal, status, entry, exit_price,
                             None if pnl is None else round(pnl, 6), pnl is not None])
    return out.getvalue().encode("utf-8")


def run(directory):
    ledger = directory / "candidate.csv"
    inputs = directory / "inputs.json"
    data = compute()
    ledger.write_bytes(data)
    inputs.write_text(json.dumps(contract(data, "Bar replay"), indent=2) + "\n", encoding="utf-8", newline="\n")
    result = check(ledger, inputs, "Bar replay")
    (directory / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    for w in result["windows"]:
        actual = w["actual"]
        print(w["dataset"], w["window"], f'{actual["wins"]}/{actual["counted"]}',
              "counted", ",".join(actual["included"]), "winners", ",".join(actual["winners"]) or "-")
    if not result["passed"]:
        print("First difference", result["first_difference"])
        return 1
    print("PASS 16 recalculated rows against 16 recorded synthetic rows")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="A new directory for the CSV, rules and report")
    args = parser.parse_args()
    if args.export:
        try:
            args.export.mkdir()
        except FileExistsError:
            parser.error("Choose a new directory. Existing reports are preserved.")
        raise SystemExit(run(args.export))
    with TemporaryDirectory() as tmp:
        raise SystemExit(run(Path(tmp)))
