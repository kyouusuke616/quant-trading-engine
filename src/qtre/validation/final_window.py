"""E4 final-window guard: pre-registration seal, one-shot opening, hash-chained access log.

Software guard only: anyone who reads the final-test files directly bypasses it, and a
hash chain is not a signature. Development code must never import this module or name the
final-test path; `tests/test_e4_final_window.py` enforces that statically with `ast`.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from qtre.validation.selection import AttemptRegistry

SEAL_SCHEMA = "e4-seal-v1"
LOG_SCHEMA = "e4-access-log-v1"
GENESIS = "0" * 64


class FinalWindowError(ValueError):
    """Opening refused or the seal/log is invalid."""


def _canon(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel(path: Path, base: Path) -> str:
    return path.resolve().relative_to(base.resolve()).as_posix()


def create_seal(seal_path: str | Path, *, base_dir: str | Path, protocol_docs: Sequence[str | Path],
                cuts: Mapping[str, Any], registry_path: str | Path, final_data_manifest: str | Path,
                now: datetime | None = None) -> dict[str, Any]:
    """Seal protocol, cuts, attempt digest and the separate final-data manifest (write once)."""
    base = Path(base_dir)
    registry = AttemptRegistry.load(registry_path)
    body = {"schema": SEAL_SCHEMA, "sealed_at": (now or datetime.now(timezone.utc)).isoformat(),
            "documents": {_rel(Path(p), base): _sha(Path(p)) for p in protocol_docs},
            "cuts": dict(cuts), "cuts_sha256": hashlib.sha256(_canon(dict(cuts))).hexdigest(),
            "registry_file": _rel(Path(registry_path), base), "registry_digest": registry.digest(),
            "attempt_count": len(registry),
            "final_data": {"manifest": _rel(Path(final_data_manifest), base),
                           "sha256": _sha(Path(final_data_manifest))}}
    seal = {**body, "seal_sha256": hashlib.sha256(_canon(body)).hexdigest()}
    try:
        with Path(seal_path).open("xb") as stream:
            stream.write(_canon(seal) + b"\n")
    except FileExistsError:
        raise FinalWindowError("seal already exists; a seal is never replaced") from None
    return seal


def verify_access_log(text: str) -> list[dict[str, Any]]:
    """Replay the chain; raise FinalWindowError on any alteration."""
    prev, rows = GENESIS, []
    for index, line in enumerate(text.splitlines()):
        entry = json.loads(line)
        body = {k: v for k, v in entry.items() if k not in ("hash", "prev_hash")}
        if entry.get("prev_hash") != prev:
            raise FinalWindowError(f"access log entry {index}: broken chain")
        if entry.get("hash") != hashlib.sha256(prev.encode() + _canon(body)).hexdigest():
            raise FinalWindowError(f"access log entry {index}: hash mismatch")
        if body.get("seq") != index:
            raise FinalWindowError(f"access log entry {index}: bad sequence")
        prev = entry["hash"]
        rows.append(entry)
    return rows


class FinalWindowGuard:
    def __init__(self, seal_path: str | Path, log_path: str | Path, base_dir: str | Path) -> None:
        self.seal_path, self.log_path, self.base = Path(seal_path), Path(log_path), Path(base_dir)

    def _entries(self) -> list[dict[str, Any]]:
        if not self.log_path.exists():
            return []
        return verify_access_log(self.log_path.read_text(encoding="utf-8"))

    def _append(self, entries: list[dict[str, Any]], event: str, reason: str, seal_sha: str | None,
                now: datetime | None) -> None:
        prev = entries[-1]["hash"] if entries else GENESIS
        body = {"schema": LOG_SCHEMA, "seq": len(entries), "event": event, "reason": reason,
                "seal_sha256": seal_sha, "at": (now or datetime.now(timezone.utc)).isoformat()}
        entry = {**body, "prev_hash": prev, "hash": hashlib.sha256(prev.encode() + _canon(body)).hexdigest()}
        with self.log_path.open("ab") as stream:
            stream.write(_canon(entry) + b"\n")

    def _check_seal(self) -> tuple[dict[str, Any], Path]:
        try:
            seal = json.loads(self.seal_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise FinalWindowError(f"no valid seal: {exc}") from exc
        body = {k: v for k, v in seal.items() if k != "seal_sha256"}
        if seal.get("schema") != SEAL_SCHEMA or seal.get("seal_sha256") != hashlib.sha256(_canon(body)).hexdigest():
            raise FinalWindowError("seal is not intact")
        for rel, expected in seal["documents"].items():
            if _sha(self.base / rel) != expected:
                raise FinalWindowError(f"protocol document changed after sealing: {rel}")
        if hashlib.sha256(_canon(seal["cuts"])).hexdigest() != seal["cuts_sha256"]:
            raise FinalWindowError("cuts changed after sealing")
        registry = AttemptRegistry.load(self.base / seal["registry_file"])
        if registry.digest() != seal["registry_digest"]:
            raise FinalWindowError("attempt registry changed after sealing (new attempts invalidate the seal)")
        final = self.base / seal["final_data"]["manifest"]
        if _sha(final) != seal["final_data"]["sha256"]:
            raise FinalWindowError("final-data manifest changed after sealing")
        return seal, final

    def open(self, purpose: str, now: datetime | None = None) -> Path:
        """Return the final-data manifest path once; log the opening or the refusal."""
        entries = self._entries()  # a broken log is itself a refusal (raises)
        seal_sha = None
        try:
            if any(e["event"] == "opened" for e in entries):
                raise FinalWindowError("final window already opened; second opening refused")
            seal, final = self._check_seal()
            seal_sha = seal["seal_sha256"]
        except FinalWindowError as exc:
            self._append(entries, "refused", str(exc), seal_sha, now)
            raise
        self._append(entries, "opened", purpose, seal_sha, now)
        return final
