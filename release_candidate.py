"""Build a byte-reproducible synthetic preview from a reviewed checkout."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from check_ledger import COLUMNS

ROOT = Path(__file__).resolve().parent
CANDIDATE = "synthetic-v0.1.0-rc.1"
SOURCES = ("LICENSE", "PORTABLE.md", "demo.py", "bar_replay.py", "check_bundle.py",
           "check_ledger.py", "settings.py", "controlled.csv")
PRICES = "304cc51028da90e3bbf9d2a242e99f417dea646d106ede84ebd2c6867a97423b"
RECORDED = "57c4ee50e55ce1674e5cfe2830dab2d016f6087799ce83f64f2fb9ae63b4518b"


def selected(path):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    with path.open(encoding="utf-8", newline="") as src:
        rows = csv.reader(src, strict=True)
        if next(rows, None) != COLUMNS:
            raise ValueError("unexpected ledger header")
        writer.writerow(COLUMNS)
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ValueError("unexpected ledger columns")
            if row[0] in ("controlled", "flat") and row[3] == "Heatwave":
                writer.writerow(row)
    data = out.getvalue().encode("utf-8")
    if sha256(data).hexdigest() != RECORDED:
        raise ValueError("review changes to the 16 recorded rows before packaging")
    return data


def archive(root=ROOT):
    files = {}
    for name in SOURCES:
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular source file required")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        files["README.md" if name == "PORTABLE.md" else name] = data
    if sha256(files["controlled.csv"]).hexdigest() != PRICES:
        raise ValueError("review changes to the synthetic price series")
    files["reference-run/trades.csv"] = selected(root / "reference-run" / "trades.csv")
    files["SHA256SUMS"] = "".join(
        f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode("ascii")
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", type=Path, help="New ZIP file, never overwritten")
    group.add_argument("--verify", type=Path, help="Compare bytes to this checkout without extracting or executing")
    args = parser.parse_args()
    try:
        expected = archive()
        if args.build:
            with args.build.open("xb") as dst:
                dst.write(expected)
        else:
            with args.verify.open("rb") as src:
                if src.read(len(expected)+1) != expected:
                    print("MISMATCH with reviewed checkout")
                    return 1
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(CANDIDATE, sha256(expected).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
