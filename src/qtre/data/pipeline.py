"""Offline, reproducible data pipeline: validated snapshot -> CSV + manifest.

No network is used. The only sources accepted are versioned snapshots (see
``contrato-snapshot-v2.md``). Real-market downloads stay behind the B3 source
gate; this module never claims market performance.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any

from qtre.data.snapshot import Snapshot, load_snapshot

PIPELINE_VERSION = 1
BAR_COLUMNS = (
    "instrument_id", "session", "open", "high", "low", "close", "volume_shares",
    "volume_brl", "currency", "adjustment_basis", "observed_at", "available_at",
)
_NUMERIC = ("open", "high", "low", "close", "volume_shares", "volume_brl")


class DataValidationError(ValueError):
    """Persisted data violates a pipeline invariant."""


def _file_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _parse_collected_at(value: str | None) -> str:
    if value is None:
        moment = datetime.now(timezone.utc).replace(microsecond=0)
    else:
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise DataValidationError(f"collected_at is not ISO-8601: {value!r}") from exc
        if moment.tzinfo is None:
            raise DataValidationError("collected_at must carry a UTC offset")
        moment = moment.astimezone(timezone.utc)
    return moment.isoformat().replace("+00:00", "Z")


def validate_bars_csv(path: str | Path) -> int:
    """Re-read a persisted bars CSV and enforce structural invariants; return row count."""
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if tuple(header or ()) != BAR_COLUMNS:
            raise DataValidationError(f"{path}: unexpected header {header}")
        previous: tuple[str, str] | None = None
        count = 0
        for line, row in enumerate(reader, start=2):
            if len(row) != len(BAR_COLUMNS) or any(cell.strip() == "" for cell in row):
                raise DataValidationError(f"{path}:{line}: empty or missing cell")
            record = dict(zip(BAR_COLUMNS, row))
            for field in _NUMERIC:
                try:
                    number = float(record[field])
                except ValueError as exc:
                    raise DataValidationError(f"{path}:{line}: {field} not numeric") from exc
                if not math.isfinite(number) or number <= 0:
                    raise DataValidationError(f"{path}:{line}: {field} must be finite and positive")
            key = (record["instrument_id"], record["session"])
            if previous is not None:
                if key == previous:
                    raise DataValidationError(f"{path}:{line}: duplicate {key}")
                if key < previous:
                    raise DataValidationError(f"{path}:{line}: rows not ordered at {key}")
            previous = key
            count += 1
    if count == 0:
        raise DataValidationError(f"{path}: no rows")
    return count


def build_dataset(source: str | Path, output: str | Path, *, collected_at: str | None = None) -> dict[str, Any]:
    """Persist a validated snapshot's bars as CSV with a manifest recording the collection date."""
    source, output = Path(source), Path(output)
    snapshot: Snapshot = load_snapshot(source)
    rows = sorted(snapshot.payload["bars"], key=lambda bar: (bar["instrument_id"], bar["session"]))
    output.mkdir(parents=True, exist_ok=True)
    bars_path = output / "bars.csv"
    with bars_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(BAR_COLUMNS)
        for bar in rows:
            writer.writerow([json.dumps(bar[c]) if c in _NUMERIC else bar[c] for c in BAR_COLUMNS])
    count = validate_bars_csv(bars_path)
    manifest = {
        "pipeline_version": PIPELINE_VERSION,
        "collected_at": _parse_collected_at(collected_at),
        "source": {"path": source.name, "file_sha256": _file_sha256(source),
                   "snapshot_id": snapshot.snapshot_id, "snapshot_content_hash": snapshot.content_hash,
                   "network": False},
        "outputs": {"bars.csv": {"sha256": _file_sha256(bars_path), "rows": count}},
        "disclaimer": "synthetic or offline snapshot; no market performance is claimed",
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify_dataset(output: str | Path) -> dict[str, Any]:
    """Re-validate a persisted dataset against its manifest (hash, rows, invariants)."""
    output = Path(output)
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if not manifest.get("collected_at"):
        raise DataValidationError("manifest lacks collected_at")
    for name, meta in manifest["outputs"].items():
        if _file_sha256(output / name) != meta["sha256"]:
            raise DataValidationError(f"{name}: hash mismatch")
        if validate_bars_csv(output / name) != meta["rows"]:
            raise DataValidationError(f"{name}: row count mismatch")
    return manifest
