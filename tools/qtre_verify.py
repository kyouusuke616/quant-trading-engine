"""Verify an E4 reproducibility receipt with the standard library only.

Exit codes: 0 valid, 1 invalid, 2 unreadable input. Works under `python -I`.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qtre.reporting.receipt import verify_receipt  # noqa: E402


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: qtre_verify.py RECEIPT.json", file=sys.stderr)
        return 2
    report = verify_receipt(args[0])
    if report["status"] == "UNREADABLE":
        print(f"UNREADABLE: {report['detail']}")
        return 2
    for check in report["checks"]:
        print(f"[{'OK' if check['ok'] else 'FAIL'}] {check['name']}: {check['detail']}")
    for warning in report["warnings"]:
        print(f"[WARN] {warning}")
    print(f"RESULT: {report['status']}")
    return 0 if report["status"] == "VALID" else 1


if __name__ == "__main__":
    raise SystemExit(main())
