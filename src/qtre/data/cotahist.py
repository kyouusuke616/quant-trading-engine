"""Parser for B3 COTAHIST raw daily bars (layout rev. 2.0, 245-char fixed width).

Scope: bytes -> typed, validated raw records plus provenance. It makes no claim about
``available_at`` (the file header only has a generation date), identity persistence
across ticker changes, corporate-action adjustment or execution at the open.
Prices stay raw BRL ``Decimal``; a zero price field means "no value" and becomes ``None``.
Licensed data must stay outside Git; tests use fabricated fixtures only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Iterator
import zipfile

LINE_WIDTH = 245
ENCODING = "latin-1"


class CotahistError(ValueError):
    """The file violates the COTAHIST layout or a basic integrity check."""


# (name, start, end) in 1-based inclusive layout positions of the daily record (type 01).
_FIELDS = {
    "tipreg": (1, 2), "data": (3, 10), "codbdi": (11, 12), "codneg": (13, 24),
    "tpmerc": (25, 27), "nomres": (28, 39), "especi": (40, 49), "prazot": (50, 52),
    "modref": (53, 56), "preabe": (57, 69), "premax": (70, 82), "premin": (83, 95),
    "premed": (96, 108), "preult": (109, 121), "preofc": (122, 134), "preofv": (135, 147),
    "totneg": (148, 152), "quatot": (153, 170), "voltot": (171, 188), "preexe": (189, 201),
    "indopc": (202, 202), "datven": (203, 210), "fatcot": (211, 217), "ptoexe": (218, 230),
    "codisi": (231, 242), "dismes": (243, 245),
}


@dataclass(frozen=True)
class CotahistHeader:
    file_name: str
    origin: str
    generated_on: date


@dataclass(frozen=True)
class CotahistBar:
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
    close: Decimal | None  # last trade price (PREULT), not an adjusted close
    best_bid: Decimal | None
    best_ask: Decimal | None
    trades: int
    volume_shares: int
    volume_brl: Decimal
    quote_factor: int  # 1 = price per share, 1000 = price per lot of 1000
    isin: str
    source_line: int


@dataclass(frozen=True)
class CotahistFile:
    header: CotahistHeader
    bars: tuple[CotahistBar, ...]
    sha256: str


def _slice(line: str, name: str) -> str:
    start, end = _FIELDS[name]
    return line[start - 1 : end]


def _int(text: str, where: str) -> int:
    if not text.isdigit():
        raise CotahistError(f"{where}: expected digits, got {text!r}")
    return int(text)


def _date(text: str, where: str) -> date:
    try:
        return datetime.strptime(text, "%Y%m%d").date()
    except ValueError:
        raise CotahistError(f"{where}: invalid date {text!r}") from None


def _price(text: str, where: str) -> Decimal | None:
    value = Decimal(_int(text, where)) / 100
    return value if value > 0 else None


def parse_header(line: str) -> CotahistHeader:
    if len(line) != LINE_WIDTH or line[:2] != "00":
        raise CotahistError("header: expected type 00 with 245 columns")
    return CotahistHeader(line[2:15].strip(), line[15:23].strip(), _date(line[23:31], "header date"))


def parse_bar(line: str, line_number: int) -> CotahistBar:
    where = f"line {line_number}"
    if len(line) != LINE_WIDTH:
        raise CotahistError(f"{where}: expected {LINE_WIDTH} columns, got {len(line)}")
    f = lambda name: _slice(line, name)  # noqa: E731
    open_, high, low, close = (_price(f(n), f"{where} {n}") for n in ("preabe", "premax", "premin", "preult"))
    trades, shares = _int(f("totneg"), where), _int(f("quatot"), where)
    volume = Decimal(_int(f("voltot"), where)) / 100
    factor = _int(f("fatcot"), where)
    if factor not in (1, 1000):
        raise CotahistError(f"{where}: unsupported quote factor {factor}")
    if trades > 0:
        if None in (open_, high, low, close):
            raise CotahistError(f"{where}: traded bar with missing OHLC")
        if not (low <= open_ <= high and low <= close <= high):
            raise CotahistError(f"{where}: OHLC inconsistent")
    return CotahistBar(
        session=_date(f("data"), where), bdi_code=f("codbdi"), ticker=f("codneg").strip(),
        market_type=f("tpmerc"), short_name=f("nomres").strip(), specification=f("especi").strip(),
        currency=f("modref").strip(), open=open_, high=high, low=low,
        average=_price(f("premed"), where), close=close,
        best_bid=_price(f("preofc"), where), best_ask=_price(f("preofv"), where),
        trades=trades, volume_shares=shares, volume_brl=volume, quote_factor=factor,
        isin=f("codisi").strip(), source_line=line_number,
    )


def parse_lines(lines: Iterator[str]) -> tuple[CotahistHeader, tuple[CotahistBar, ...]]:
    header: CotahistHeader | None = None
    bars: list[CotahistBar] = []
    seen: set[tuple[date, str, str, str]] = set()
    trailer_count: int | None = None
    total = 0
    for number, raw in enumerate(lines, start=1):
        line = raw.rstrip("\r\n")
        if not line:
            continue
        total += 1
        kind = line[:2]
        if kind == "00" and number == 1:
            header = parse_header(line)
        elif kind == "01" and header is not None and trailer_count is None:
            bar = parse_bar(line, number)
            key = (bar.session, bar.bdi_code, bar.ticker, bar.market_type)
            if key in seen:
                raise CotahistError(f"line {number}: duplicate record {key}")
            seen.add(key)
            bars.append(bar)
        elif kind == "99" and header is not None and trailer_count is None:
            if len(line) != LINE_WIDTH:
                raise CotahistError("trailer: expected 245 columns")
            trailer_count = _int(line[31:42], "trailer count")
        else:
            raise CotahistError(f"line {number}: unexpected record type {kind!r}")
    if header is None:
        raise CotahistError("missing header")
    if trailer_count is None:
        raise CotahistError("missing trailer (truncated file?)")
    if trailer_count != total:
        raise CotahistError(f"trailer count {trailer_count} != lines {total}")
    return header, tuple(bars)


def read_cotahist(path: str | Path) -> CotahistFile:
    """Read a .TXT or a .zip holding one .TXT; return records and the SHA-256 of the raw bytes."""
    data = Path(path).read_bytes()
    content = data
    if zipfile.is_zipfile(BytesIO(data)):
        with zipfile.ZipFile(BytesIO(data)) as archive:
            names = [n for n in archive.namelist() if not n.endswith("/")]
            if len(names) != 1:
                raise CotahistError(f"zip must hold exactly one file, found {len(names)}")
            content = archive.read(names[0])
    header, bars = parse_lines(iter(content.decode(ENCODING).splitlines()))
    return CotahistFile(header=header, bars=bars, sha256=sha256(data).hexdigest())
