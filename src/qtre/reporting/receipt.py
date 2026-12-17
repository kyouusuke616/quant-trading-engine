"""E4 reproducibility receipt and its independent verifier (standard library only).

The receipt ties one F1 run to its dataset, configuration, attempt registry,
decision-trail chain, audit report and pre-registration documents by SHA-256.
Limits: a hash chain is not a signature (whoever rewrites every file and the
receipt is not detected) and `created_at` is informational, not proof of date,
because no external time anchor was approved (gate G3).
"""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

from qtre.data.snapshot import load_snapshot
from qtre.reporting import ReplayError, replay_f1
from qtre.reporting.decision_trail import TrailError, config_hash, verify_jsonl
from qtre.validation import audit_f1_run
from qtre.validation.selection import AttemptRegistry

RECEIPT_SCHEMA = "e4-receipt-v1"
ANCHOR_NOTE = "no external time anchor (gate G3 not approved); created_at is not proof of date"


class ReceiptError(ValueError):
    """The receipt cannot be built or read."""


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError as exc:
        raise ReceiptError(f"{path} is outside the receipt directory {base}") from exc


def git_identity(repo_root: Path) -> dict[str, Any]:
    """Commit and dirty flag; null (never guessed) when git is unavailable."""
    git = shutil.which("git")
    out: dict[str, Any] = {"git_commit": None, "dirty": None,
                           "python": sys.version.split()[0], "platform": platform.platform()}
    if git is None:
        return out
    try:
        head = subprocess.run([git, "-C", str(repo_root), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True, timeout=20).stdout.strip()
        status = subprocess.run([git, "-C", str(repo_root), "status", "--porcelain"], capture_output=True,
                                text=True, check=True, timeout=20).stdout
    except (subprocess.SubprocessError, OSError):
        return out
    out["git_commit"], out["dirty"] = head, bool(status.strip())
    return out


def _seeds(seeds: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    out = {}
    for component, item in sorted(seeds.items()):
        seed, reason = item.get("seed"), item.get("reason")
        if seed is None and not reason:
            raise ReceiptError(f"{component}: null seed requires a reason")
        if seed is not None and not isinstance(seed, int):
            raise ReceiptError(f"{component}: seed must be an integer or null")
        out[component] = {"seed": seed, "reason": reason}
    return out


def build_receipt(run_dir: str | Path, *, base_dir: str | Path, registry_path: str | Path,
                  seeds: Mapping[str, Mapping[str, Any]], trail_path: str | Path | None = None,
                  preregistration: Sequence[str | Path] = (), cuts: Mapping[str, Any] | None = None,
                  code: Mapping[str, Any] | None = None, repo_root: str | Path | None = None,
                  now: datetime | None = None) -> dict[str, Any]:
    """Build the receipt dict; paths inside are relative to `base_dir`."""
    base, root = Path(base_dir), Path(run_dir)
    manifest = json.loads((root / "manifest.json").read_text())
    run = manifest["run"]
    audit = audit_f1_run(root)
    if audit["status"] != "VALID":
        raise ReceiptError(f"run is not auditable: {audit['findings']}")
    snapshot = load_snapshot(root / "snapshot.json")
    sessions = sorted(r["session"] for r in snapshot.payload["calendar"]["sessions"])
    registry = AttemptRegistry.load(registry_path)
    trail = None
    if trail_path is not None:
        text = Path(trail_path).read_text(encoding="utf-8")
        count = verify_jsonl(text)
        entries = [json.loads(line) for line in text.splitlines() if line]
        trail = {"file": _rel(Path(trail_path), base), "entries": count,
                 "head_hash": entries[-1]["hash"] if entries else None,
                 "config_hash": entries[0]["config_hash"] if entries else None}
    docs = {_rel(Path(p), base): sha256_file(Path(p)) for p in preregistration}
    cuts_value = dict(cuts or {})
    return {
        "schema_version": RECEIPT_SCHEMA,
        "run_id": run["run_id"],
        "created_at": (now or datetime.now(timezone.utc)).isoformat(),
        "time_anchor": None, "time_anchor_note": ANCHOR_NOTE,
        "dataset": {"snapshot_hash": run["snapshot_hash"], "calendar_id": run["calendar_id"],
                    "first_session": sessions[0], "last_session": sessions[-1]},
        "config_hash": config_hash(run["config"]),
        "code": dict(code) if code is not None else git_identity(Path(repo_root or Path.cwd())),
        "randomness": _seeds(seeds),
        "attempts": {"registry_file": _rel(Path(registry_path), base), "digest": registry.digest(),
                     "count": len(registry)},
        "trail": trail,
        "execution": {"run_dir": _rel(root, base), "manifest_sha256": sha256_file(root / "manifest.json"),
                      "audit_sha256": sha256_file(root / "audit.json"), "audit_status": audit["status"]},
        "preregistration": {"documents": docs, "cuts": cuts_value,
                            "cuts_sha256": hashlib.sha256(canonical(cuts_value)).hexdigest()},
    }


def write_receipt(receipt: Mapping[str, Any], path: str | Path) -> None:
    """Write once; refuse to overwrite a different receipt."""
    data = canonical(receipt) + b"\n"
    target = Path(path)
    try:
        with target.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        if target.read_bytes() != data:
            raise ReceiptError("existing receipt differs") from None


def _check(checks: list, name: str, fn) -> None:
    try:
        detail = fn()
        checks.append({"name": name, "ok": True, "detail": detail or "ok"})
    except (ReceiptError, ReplayError, TrailError, ValueError, KeyError, TypeError, OSError) as exc:
        checks.append({"name": name, "ok": False, "detail": f"{type(exc).__name__}: {exc}"})


def _must(actual, expected, label):
    if actual != expected:
        raise ReceiptError(f"{label}: receipt {expected!r}, recomputed {actual!r}")


def verify_receipt(receipt_path: str | Path) -> dict[str, Any]:
    """Recompute every claim. status: VALID, INVALID or UNREADABLE (never raises on tampering)."""
    path = Path(receipt_path)
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if receipt.get("schema_version") != RECEIPT_SCHEMA:
            raise ValueError("unsupported receipt schema")
        base = path.parent
        run_dir = base / receipt["execution"]["run_dir"]
        for key in ("dataset", "attempts", "randomness", "preregistration", "code"):
            receipt[key]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"status": "UNREADABLE", "checks": [], "warnings": [], "detail": str(exc)}
    checks: list[dict[str, Any]] = []
    warnings: list[str] = []
    manifest: dict[str, Any] = {}

    def manifest_check():
        manifest.update(json.loads((run_dir / "manifest.json").read_text()))
        _must(sha256_file(run_dir / "manifest.json"), receipt["execution"]["manifest_sha256"], "manifest sha256")
        _must(manifest["run"]["run_id"], receipt["run_id"], "run_id")
        _must(manifest["run"]["snapshot_hash"], receipt["dataset"]["snapshot_hash"], "snapshot hash")
        _must(config_hash(manifest["run"]["config"]), receipt["config_hash"], "config hash")

    def replay_check():
        _must(replay_f1(run_dir)["run_id"], receipt["run_id"], "replayed run_id")

    def audit_check():
        _must(sha256_file(run_dir / "audit.json"), receipt["execution"]["audit_sha256"], "audit.json sha256")
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "run"
            shutil.copytree(run_dir, copy)
            (copy / "audit.json").unlink()
            fresh = audit_f1_run(copy)
            _must(fresh["status"], "VALID", "re-executed audit status")
            _must((copy / "audit.json").read_bytes(), (run_dir / "audit.json").read_bytes(), "audit.json bytes")

    def registry_check():
        registry = AttemptRegistry.load(base / receipt["attempts"]["registry_file"])
        _must(registry.digest(), receipt["attempts"]["digest"], "attempt registry digest")
        _must(len(registry), receipt["attempts"]["count"], "attempt count")

    def trail_check():
        trail = receipt.get("trail")
        if trail is None:
            return "no trail referenced"
        text = (base / trail["file"]).read_text(encoding="utf-8")
        _must(verify_jsonl(text), trail["entries"], "trail entries")
        rows = [json.loads(line) for line in text.splitlines() if line]
        _must(rows[-1]["hash"] if rows else None, trail["head_hash"], "trail head hash")

    def prereg_check():
        pre = receipt["preregistration"]
        for rel, expected in pre["documents"].items():
            _must(sha256_file(base / rel), expected, f"document {rel}")
        _must(hashlib.sha256(canonical(pre["cuts"])).hexdigest(), pre["cuts_sha256"], "cuts hash")

    def randomness_check():
        for component, item in receipt["randomness"].items():
            if item.get("seed") is None and not item.get("reason"):
                raise ReceiptError(f"{component}: null seed without reason")

    _check(checks, "manifest", manifest_check)
    _check(checks, "replay", replay_check)
    _check(checks, "audit_reexecution", audit_check)
    _check(checks, "attempt_registry", registry_check)
    _check(checks, "decision_trail", trail_check)
    _check(checks, "preregistration", prereg_check)
    _check(checks, "randomness", randomness_check)
    if receipt["code"].get("dirty"):
        warnings.append("receipt was produced from a dirty working tree (uncommitted changes)")
    if receipt["code"].get("git_commit") is None:
        warnings.append("code identity unavailable (no git commit recorded)")
    warnings.append(receipt.get("time_anchor_note") or ANCHOR_NOTE)
    status = "VALID" if all(c["ok"] for c in checks) else "INVALID"
    return {"status": status, "checks": checks, "warnings": warnings, "run_id": receipt["run_id"]}
