"""Build or verify the offline CSV dataset (`make data`)."""

from __future__ import annotations

import argparse
from pathlib import Path

from qtre.data.pipeline import DataValidationError, build_dataset, verify_dataset
from qtre.data.snapshot import SnapshotError

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(ROOT / "examples/synthetic_normal_v1.json"))
    parser.add_argument("--output", default=str(ROOT / "data"))
    parser.add_argument(
        "--collected-at", default=None, help="ISO-8601 with offset; default: now (UTC)"
    )
    args = parser.parse_args()
    try:
        manifest = build_dataset(args.source, args.output, collected_at=args.collected_at)
        verify_dataset(args.output)
    except (DataValidationError, SnapshotError, OSError) as exc:
        print(f"DATA INVALID: {exc}")
        return 2
    rows = manifest["outputs"]["bars.csv"]["rows"]
    print(f"DATA OK: {rows} bars, collected_at={manifest['collected_at']}, output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
