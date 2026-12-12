"""Lossless COTAHIST reader: keeps every type-01 record and flags anomalies.

Complements the strict ``cotahist.parse_bar`` (which rejects anomalies). Here nothing is
dropped, corrected, adjusted or forward-filled: prices stay raw BRL ``Decimal`` (zero field
-> ``None``), the quote factor is stored as found, and each anomaly is a named flag so a
later stage must decide explicitly what to do. File-level integrity (header, trailer count,
line width, record types) is still enforced and raises ``CotahistError``.
Makes no claim about ``available_at``, identity persistence or open execution.
Licensed data must stay outside Git.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Iterator
import zipfile

from qtre.data.cotahist import (
    ENCODING,
    LINE_WIDTH,
    CotahistError,
    CotahistHeader,
    _date,
    _int,
    _slice,
    parse_header,
)

STANDARD_FACTORS = (1, 1000)

FLAGS = (
    "NONSTANDARD_QUOTE_FACTOR",
    "TRADED_MISSING_OHLC",
    "OHLC_INCONSISTENT",
    "TRADES_WITHOUT_QUANTITY",
    "QUANTITY_WITHOUT_TRADES",
    "DUPLICATE_KEY",
    "UTF8_ENCODED_LINE",
)


@dataclass(frozen=True)
class FullBar:
    session: date
    bdi_code: str
    ticker: str
    market_type: str
    short_name: str
    specification: str
    currency: str
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    average: Decimal | None
    close: Decimal | None
    best_bid: Decimal | None
    best_ask: Decimal | None
    trades: int
    volume_shares: int
    volume_brl: Decimal
    quote_factor: int
    isin: str
    source_line: int
    flags: tuple[str, ...]


def _price(text: str, where: str) -> Decimal | None:
    value = Decimal(_int(text, where)) / 100
    return value if value > 0 else None


def parse_full_bar(line: str, number: int, duplicate: bool = False) -> FullBar:
    where = f"line {number}"
    if len(line) != LINE_WIDTH:
        raise CotahistError(f"{where}: expected {LINE_WIDTH} columns, got {len(line)}")
    f = lambda name: _slice(line, name)  # noqa: E731
    o, h, lo, c = (_price(f(n), f"{where} {n}") for n in ("preabe", "premax", "premin", "preult"))
    trades, shares = _int(f("totneg"), where), _int(f("quatot"), where)
    volume = Decimal(_int(f("voltot"), where)) / 100
    factor = _int(f("fatcot"), where)
    flags: list[str] = []
    if factor not in STANDARD_FACTORS:
        flags.append("NONSTANDARD_QUOTE_FACTOR")
    if trades > 0 and None in (o, h, lo, c):
        flags.append("TRADED_MISSING_OHLC")
    present = [p for p in (o, h, lo, c) if p is not None]
    if h is not None and lo is not None and (lo > h or any(p < lo or p > h for p in present)):
        flags.append("OHLC_INCONSISTENT")
    if trades > 0 and shares == 0:
        flags.append("TRADES_WITHOUT_QUANTITY")
    if shares > 0 and trades == 0:
        flags.append("QUANTITY_WITHOUT_TRADES")
    if duplicate:
        flags.append("DUPLICATE_KEY")
    return FullBar(
        session=_date(f("data"), where), bdi_code=f("codbdi"), ticker=f("codneg").strip(),
        market_type=f("tpmerc"), short_name=f("nomres").strip(), specification=f("especi").strip(),
        currency=f("modref").strip(), open=o, high=h, low=lo, average=_price(f("premed"), where),
        close=c, best_bid=_price(f("preofc"), where), best_ask=_price(f("preofv"), where),
        trades=trades, volume_shares=shares, volume_brl=volume, quote_factor=factor,
        isin=f("codisi").strip(), source_line=number, flags=tuple(flags),
    )


@dataclass
class ReadSummary:
    header: CotahistHeader
    sha256: str
    records: int
    trailer_count: int
    flag_counts: Counter
    market_counts: Counter
    factor_counts: Counter
    trailer_convention: str = "all_lines"


def _content(path: Path) -> tuple[bytes, str]:
    data = path.read_bytes()
    content = data
    if zipfile.is_zipfile(BytesIO(data)):
        with zipfile.ZipFile(BytesIO(data)) as archive:
            names = [n for n in archive.namelist() if not n.endswith("/")]
            if len(names) != 1:
                raise CotahistError(f"zip must hold exactly one file, found {len(names)}")
            content = archive.read(names[0])
    return content, sha256(data).hexdigest()


def iter_full(path: str | Path, summary_out: list[ReadSummary] | None = None) -> Iterator[FullBar]:
    """Stream every record; after exhaustion append a ``ReadSummary`` to ``summary_out``."""
    content, digest = _content(Path(path))
    header: CotahistHeader | None = None
    trailer: int | None = None
    total = records = 0
    seen: set[tuple[str, ...]] = set()
    flags, markets, factors = Counter(), Counter(), Counter()
    raw_lines = content.split(b"\n")
    if raw_lines and raw_lines[-1] == b"":
        raw_lines.pop()
    for number, raw_bytes in enumerate(raw_lines, start=1):
        raw_bytes = raw_bytes.rstrip(b"\r")
        if not raw_bytes:
            continue
        line, utf8 = raw_bytes.decode(ENCODING), False
        if len(line) != LINE_WIDTH:
            # a few lines carry UTF-8 multibyte text inside a latin-1 file; accept only
            # if the UTF-8 reading restores the fixed width exactly, and flag it
            try:
                alt = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                alt = ""
            if len(alt) == LINE_WIDTH:
                line, utf8 = alt, True
        total += 1
        kind = line[:2]
        if kind == "00" and number == 1:
            header = parse_header(line)
        elif kind == "01" and header is not None and trailer is None:
            # term/option/forward contracts share ticker+market: add term, strike, expiry, ISIN
            key = (line[2:10], line[10:12], line[12:24].strip(), line[24:27], line[49:52],
                   line[188:201], line[202:210], line[230:242])
            bar = parse_full_bar(line, number, duplicate=key in seen)
            if utf8:
                bar = replace(bar, flags=(*bar.flags, "UTF8_ENCODED_LINE"))
            seen.add(key)
            records += 1
            flags.update(bar.flags)
            markets[bar.market_type] += 1
            factors[bar.quote_factor] += 1
            yield bar
        elif kind == "99" and header is not None and trailer is None:
            if len(line) != LINE_WIDTH:
                raise CotahistError("trailer: expected 245 columns")
            trailer = _int(line[31:42], "trailer count")
        else:
            raise CotahistError(f"line {number}: unexpected record type {kind!r}")
    if header is None:
        raise CotahistError("missing header")
    if trailer is None:
        raise CotahistError("missing trailer (truncated file?)")
    # B3 files declare the trailer count either over all lines (header+records+trailer)
    # or over data records only (observed in COTAHIST_A2025). Any other value is corrupt.
    if trailer == total:
        convention = "all_lines"
    elif trailer == records:
        convention = "data_records_only"
    else:
        raise CotahistError(f"trailer count {trailer} matches neither lines {total} nor records {records}")
    if summary_out is not None:
        summary_out.append(ReadSummary(header, digest, records, trailer, flags, markets, factors, convention))
