"""Ingest raw COTAHIST cash-market bars (market 010) into a local SQLite database.

Scope: copy records exactly as read by ``cotahist_full.iter_full`` into ``raw_bars`` with
file provenance. Nothing is adjusted, divided by the quote factor, forward-filled,
deduplicated or dropped inside market 010; anomalies stay as flags. Other markets
(options, term, forward, ...) are excluded and counted in ``ingest_runs``.

NOT established here: ``available_at`` (the file only has a generation date), a persistent
``instrument_id`` (ticker/ISIN are attributes, not identity), corporate actions, delisting
coverage, calendar or open-auction execution. Licensed data must stay outside Git.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import json
import sqlite3
from pathlib import Path
from typing import Iterator

from qtre.data.cotahist import CotahistError
from qtre.data.cotahist_full import FullBar, iter_full, _content

SCHEMA_VERSION = 1
MARKET = "010"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ingest_runs (
    source_file TEXT PRIMARY KEY, file_sha256 TEXT NOT NULL, header_generated_on TEXT NOT NULL,
    trailer_convention TEXT NOT NULL, records_total INTEGER NOT NULL, records_kept INTEGER NOT NULL,
    market_counts TEXT NOT NULL, flag_counts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS raw_bars (
    source_file TEXT NOT NULL, source_line INTEGER NOT NULL, session TEXT NOT NULL,
    bdi_code TEXT NOT NULL, ticker TEXT NOT NULL, isin TEXT NOT NULL, short_name TEXT NOT NULL,
    specification TEXT NOT NULL, currency TEXT NOT NULL,
    open TEXT, high TEXT, low TEXT, average TEXT, close TEXT, best_bid TEXT, best_ask TEXT,
    trades INTEGER NOT NULL, volume_shares INTEGER NOT NULL, volume_brl TEXT NOT NULL,
    quote_factor INTEGER NOT NULL, flags TEXT NOT NULL,
    PRIMARY KEY (source_file, source_line)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS raw_bars_ticker_session ON raw_bars (ticker, session);
CREATE INDEX IF NOT EXISTS raw_bars_session ON raw_bars (session);
"""

_LIMITS = {
    "available_at": "NOT_DEMONSTRATED: only the file generation date is known",
    "instrument_id": "NOT_DEMONSTRATED: ticker and ISIN are attributes, not persistent identity",
    "prices": "raw BRL as quoted; divide by quote_factor only where documented/verified",
    "scope": "market 010 only; no corporate actions, delistings, calendar or benchmark",
}


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA)
    conn.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
    conn.execute("INSERT OR IGNORE INTO meta VALUES ('limitations', ?)", (json.dumps(_LIMITS, sort_keys=True),))
    conn.commit()
    return conn


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def _row(name: str, b: FullBar) -> tuple:
    return (
        name, b.source_line, b.session.isoformat(), b.bdi_code, b.ticker, b.isin, b.short_name,
        b.specification, b.currency, _text(b.open), _text(b.high), _text(b.low), _text(b.average),
        _text(b.close), _text(b.best_bid), _text(b.best_ask), b.trades, b.volume_shares,
        _text(b.volume_brl), b.quote_factor, "|".join(b.flags),
    )


def _kept(name: str, bars: Iterator[FullBar], counts: dict[str, int]) -> Iterator[tuple]:
    for b in bars:
        counts[b.market_type] = counts.get(b.market_type, 0) + 1
        if b.market_type == MARKET:
            yield _row(name, b)


def ingest_file(conn: sqlite3.Connection, path: str | Path) -> dict:
    """Ingest one annual file atomically. Re-ingesting identical bytes is a no-op."""
    path = Path(path)
    name = path.name
    _, digest = _content(path)
    done = conn.execute("SELECT file_sha256 FROM ingest_runs WHERE source_file=?", (name,)).fetchone()
    if done:
        if done[0] != digest:
            raise CotahistError(f"{name}: already ingested with different bytes")
        return {"source_file": name, "skipped": True}
    summary: list = []
    counts: dict[str, int] = {}
    kept = 0
    with conn:
        stream = _kept(name, iter_full(path, summary), counts)
        while True:
            batch = [r for _, r in zip(range(50_000), stream)]
            if not batch:
                break
            conn.executemany("INSERT INTO raw_bars VALUES (" + ",".join("?" * 21) + ")", batch)
            kept += len(batch)
        s = summary[0]
        conn.execute(
            "INSERT INTO ingest_runs VALUES (?,?,?,?,?,?,?,?)",
            (name, digest, s.header.generated_on.isoformat(), s.trailer_convention, s.records, kept,
             json.dumps(counts, sort_keys=True), json.dumps(dict(s.flag_counts), sort_keys=True)),
        )
    return {"source_file": name, "skipped": False, "records_total": s.records, "records_kept": kept}


def verify_file(conn: sqlite3.Connection, path: str | Path) -> dict:
    """Independent check: re-scan raw bytes (no ``iter_full``) and compare with the database."""
    path = Path(path)
    name = path.name
    content, digest = _content(path)
    rows = shares = 0
    volume_cents = 0
    first: date | None = None
    last: date | None = None
    for raw in content.split(b"\n"):
        if raw[:2] != b"01" or raw[24:27] != MARKET.encode():
            continue
        rows += 1
        shares += int(raw[152:170])
        volume_cents += int(raw[170:188])
        d = raw[2:10].decode()
        first = min(first, d) if first else d
        last = max(last, d) if last else d
    db_rows, db_shares, db_first, db_last = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(volume_shares),0), MIN(session), MAX(session) "
        "FROM raw_bars WHERE source_file=?", (name,)).fetchone()
    db_cents = sum(int(Decimal(v) * 100) for (v,) in conn.execute(
        "SELECT volume_brl FROM raw_bars WHERE source_file=?", (name,)))
    stored = conn.execute("SELECT file_sha256, records_kept FROM ingest_runs WHERE source_file=?", (name,)).fetchone()
    ok = (
        stored is not None and stored[0] == digest and stored[1] == rows == db_rows
        and shares == db_shares and volume_cents == db_cents
        and (first and f"{first[:4]}-{first[4:6]}-{first[6:]}") == db_first
        and (last and f"{last[:4]}-{last[4:6]}-{last[6:]}") == db_last
    )
    return {"source_file": name, "ok": bool(ok), "rows": rows, "db_rows": db_rows,
            "volume_shares": shares, "volume_brl_cents": volume_cents}
