from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

from qtre.backtest import run_f1, run_f1_monthly
from qtre.data.snapshot import load_snapshot
from qtre.storage import Storage, StorageError, compare_with_result, persist_f1_result, verify_run


def _instant(text: str) -> datetime:
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise argparse.ArgumentTypeError("timezone is required")
    return value.astimezone(timezone.utc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m qtre.storage.cli",
                                     description="Run the synthetic F1 engine and persist the run in SQLite.")
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--decision", required=True, action="append", type=_instant,
                        help="decision instant (ISO 8601 with timezone); repeat for monthly runs")
    parser.add_argument("--control", choices=("cash", "equal_weight"),
                        help="synthetic control (single decision only)")
    parser.add_argument("--started-at", type=_instant, default=None)
    args = parser.parse_args(argv)
    decisions = sorted(args.decision)
    if args.control and len(decisions) != 1:
        parser.error("--control requires exactly one --decision")
    snapshot = load_snapshot(args.snapshot)
    if len(decisions) == 1:
        result = run_f1(snapshot, decision_at=decisions[0], control_id=args.control)
    else:
        result = run_f1_monthly(snapshot, decision_ats=tuple(decisions))
    storage = Storage(str(args.db))
    try:
        run_id = persist_f1_result(storage, snapshot, result,
                                   started_at=args.started_at or datetime.now(timezone.utc))
        verify_run(storage, run_id)
        compare_with_result(storage, result)
    except StorageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    finally:
        storage.close()
    print(run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
