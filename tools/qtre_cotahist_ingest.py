"""Ingest COTAHIST annual files (market 010) into SQLite and verify against raw bytes."""

from __future__ import annotations

import argparse
from pathlib import Path

from qtre.data.cotahist_ingest import connect, ingest_file, verify_file


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default="data/b3/cotahist")
    ap.add_argument("--db", default="data/b3/bars_raw.sqlite")
    ap.add_argument(
        "--verify", action="store_true", help="only re-check the database against the files"
    )
    args = ap.parse_args()
    conn = connect(args.db)
    failed = False
    for z in sorted(Path(args.input).glob("COTAHIST_A*.zip")):
        if not args.verify:
            print(ingest_file(conn, z), flush=True)
        report = verify_file(conn, z)
        failed |= not report["ok"]
        print(report, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
