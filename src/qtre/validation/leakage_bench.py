"""Leakage benchmark: mutate a valid F1 run and check that the auditor objects.

Every mutant carries exactly one violation, is applied to a copy of the run
directory and has the manifest hashes recomputed, so detection depends on the
causal logic and not on a broken hash. Enumeration is exhaustive and
deterministic (seed: null, no randomness).
"""

from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from typing import Callable

from qtre.data.snapshot import parse_snapshot
from qtre.reporting import _json
from qtre.validation import audit_f1_run

BENCH_SCHEMA_VERSION = 1
CATALOG = {
    "M1": "input_keys points to a future bar",
    "M2": "fill executed at or before order creation",
    "M3": "available_at of a used bar moved after the decision",
    "M4": "NAV_INCOMPLETO filled with a zero value",
    "M5": "delisted instrument removed from the dated universe",
    "M6": "orders.jsonl body altered, hash recomputed only in the manifest",
    "M7": "fill executed_at moved before its order creation (order-before-fill)",
    "N1": "neutral: JSON keys reordered with whitespace, hashes recomputed",
    "N2": "neutral: second audit of the same directory",
}
NEUTRAL = ("N1", "N2")
# Classes the current auditor is known not to detect (see docs/contrato-leakage-bench-v1.md).
# M6 was closed by the target-weight check in audit_f1_run.
KNOWN_GAPS: list[str] = []


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def _write(path: Path, rows: list[dict]) -> None:
    path.write_bytes(b"".join(_json(row) + b"\n" for row in rows))


def _rehash(root: Path) -> None:
    manifest = root / "manifest.json"
    envelope = json.loads(manifest.read_text())
    for name in envelope["files"]:
        envelope["files"][name] = sha256((root / name).read_bytes()).hexdigest()
    manifest.write_bytes(_json(envelope) + b"\n")


def _reidentify(root: Path) -> None:
    """Recompute snapshot hash, run_id and per-row run_id so replay accepts a mutated snapshot.

    Without this the benchmark would be "detected" by a stale identity, not by the causal checks.
    """
    manifest = root / "manifest.json"
    envelope = json.loads(manifest.read_text())
    run = envelope["run"]
    run["snapshot_hash"] = parse_snapshot(json.loads((root / "snapshot.json").read_text())).content_hash
    identity = {k: v for k, v in run.items() if k != "run_id"}
    run["run_id"] = sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    manifest.write_bytes(_json(envelope) + b"\n")
    for name in envelope["files"]:
        if name.endswith(".jsonl"):
            rows = _read(root / name)
            for row in rows:
                row["run_id"] = run["run_id"]
            _write(root / name, rows)


def _clean(root: Path) -> None:
    (root / "audit.json").unlink(missing_ok=True)


def _targets(base: Path) -> dict[str, int]:
    orders = _read(base / "orders.jsonl")
    snapshot = json.loads((base / "snapshot.json").read_text())
    nav = _read(base / "nav.jsonl")
    return {
        "M1": len(orders), "M2": len(_read(base / "fills.jsonl")), "M3": len(orders),
        "M4": sum(r["status"] == "NAV_INCOMPLETO" for r in nav),
        "M5": len({m["instrument_id"] for m in snapshot["payload"]["memberships"]})
        if "payload" in snapshot else len({m["instrument_id"] for m in snapshot["memberships"]}),
        "M6": len(orders), "M7": len(_read(base / "fills.jsonl")), "N1": 1, "N2": 1,
    }


def _payload(snapshot: dict) -> dict:
    return snapshot["payload"] if "payload" in snapshot else snapshot


def _mutate(root: Path, mutation: str, index: int) -> None:
    if mutation == "M1":
        orders = _read(root / "orders.jsonl")
        order = orders[index]
        bars = _payload(json.loads((root / "snapshot.json").read_text()))["bars"]
        future = sorted(b["session"] for b in bars if b["instrument_id"] == order["instrument_id"]
                        and b["available_at"] > order["created_at"])
        order["input_keys"].append(f"bar:{order['instrument_id']}:{future[0]}")
        _write(root / "orders.jsonl", orders)
    elif mutation in ("M2", "M7"):
        fills = _read(root / "fills.jsonl")
        orders = {o["order_id"]: o for o in _read(root / "orders.jsonl")}
        created = orders[fills[index]["order_id"]]["created_at"]
        fills[index]["executed_at"] = created
        _write(root / "fills.jsonl", fills)
    elif mutation == "M3":
        order = _read(root / "orders.jsonl")[index]
        key = f"bar:{order['instrument_id']}:{order['reference_session']}"
        raw = json.loads((root / "snapshot.json").read_text())
        for bar in _payload(raw)["bars"]:
            if f"bar:{bar['instrument_id']}:{bar['session']}" == key:
                created = datetime.fromisoformat(order["created_at"].replace("Z", "+00:00"))
                moved = (created + timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                bar["available_at"] = bar["ingested_at"] = moved
        (root / "snapshot.json").write_bytes(_json(raw) + b"\n")
        _reidentify(root)
    elif mutation == "M4":
        nav = _read(root / "nav.jsonl")
        incomplete = [r for r in nav if r["status"] == "NAV_INCOMPLETO"][index]
        incomplete["nav_brl"] = "0.00"
        incomplete["positions_value_brl"] = "0.00"
        _write(root / "nav.jsonl", nav)
    elif mutation == "M5":
        raw = json.loads((root / "snapshot.json").read_text())
        payload = _payload(raw)
        ident = sorted({m["instrument_id"] for m in payload["memberships"]})[index]
        payload["memberships"] = [m for m in payload["memberships"] if m["instrument_id"] != ident]
        (root / "snapshot.json").write_bytes(_json(raw) + b"\n")
        _reidentify(root)
    elif mutation == "M6":
        orders = _read(root / "orders.jsonl")
        # in range (<= cap 0.10) but wrong, so the portfolio comparison, not the cap, must catch it
        orders[index]["target_weight"] = "0.05"
        _write(root / "orders.jsonl", orders)
    elif mutation == "N1":
        for name in ("orders.jsonl", "fills.jsonl"):
            rows = _read(root / name)
            (root / name).write_bytes(b"".join(
                json.dumps(r, sort_keys=False, separators=(", ", ": ")).encode() + b"\n"
                for r in (dict(reversed(list(row.items()))) for row in rows)))
    elif mutation == "N2":
        return  # the first audit is run by the caller with the injected auditor
    else:
        raise ValueError(mutation)
    _rehash(root)


def run_leakage_bench(base_directory: str | Path,
                      auditor: Callable[[Path], dict] = audit_f1_run) -> dict:
    """Run the full catalogue against a valid F1 run; return a deterministic report."""
    base = Path(base_directory)
    with TemporaryDirectory() as tmp:
        probe = Path(tmp) / "run"
        copytree(base, probe)
        _clean(probe)
        if auditor(probe)["status"] != "VALID":
            raise ValueError("base run must be VALID")
    counts = _targets(base)
    classes, gaps = {}, []
    for mutation in CATALOG:
        detected = missed = 0
        for index in range(counts[mutation]):
            with TemporaryDirectory() as tmp:
                work = Path(tmp) / "run"
                copytree(base, work)
                _clean(work)
                _mutate(work, mutation, index)
                if mutation == "N2":
                    auditor(work)  # writes audit.json; the next call must reproduce it byte for byte
                status = auditor(work)["status"]
            flagged = status == "INVALID"
            if flagged != (mutation not in NEUTRAL):
                missed += 1
                gaps.append(f"{mutation}[{index}]")
            else:
                detected += 1
        classes[mutation] = {"description": CATALOG[mutation], "neutral": mutation in NEUTRAL,
                             "mutants": counts[mutation], "correct": detected, "wrong": missed}
    non_neutral = sum(c["mutants"] for k, c in classes.items() if k not in NEUTRAL)
    missed_total = sum(c["wrong"] for k, c in classes.items() if k not in NEUTRAL)
    false_pos = sum(c["wrong"] for k, c in classes.items() if k in NEUTRAL)
    report = {
        "bench_schema_version": BENCH_SCHEMA_VERSION, "seed": None,
        "seed_reason": "deterministic exhaustive enumeration",
        "catalog_sha256": sha256(_json(CATALOG)).hexdigest(),
        "base_manifest_sha256": sha256((base / "manifest.json").read_bytes()).hexdigest(),
        "classes": classes, "missed": missed_total, "false_positives": false_pos,
        "gaps": gaps, "not_implemented": ["M8", "M9"],
        # Descriptive only: a deterministic catalogue is not a random sample, so no
        # statistical bound on the miss rate beyond this finite catalogue is claimed.
        "observed_miss_rate": (missed_total / non_neutral) if non_neutral else None,
        "status": "PASS" if not gaps else "GAPS",
    }
    return report

