"""Painel de ativo: busca de cotações e análise descritiva (informativa).

Não alimenta o motor de backtest. Fonte pública não oficial, sem
``available_at`` por registro: não usar para decisões simuladas.
"""

from __future__ import annotations

import json
import math
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

SYMBOL_RE = re.compile(r"^[A-Z0-9]{4,6}$")
CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}.SA"
    "?range=10y&interval=1d"
)
DATA_DIR = Path(__file__).parent / "data"
CACHE_SECONDS = 60
_cache: dict[str, tuple[float, dict]] = {}


class PanelError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def normalize_symbol(raw: str) -> str:
    symbol = raw.strip().upper()
    if symbol.endswith(".SA"):
        symbol = symbol[:-3]
    if not SYMBOL_RE.match(symbol):
        raise PanelError("Ticker inválido: use 4 a 6 letras/números, ex.: BPAC11.")
    return symbol


def fetch_chart(symbol: str, opener: Callable = urllib.request.urlopen) -> dict:
    req = urllib.request.Request(
        CHART_URL.format(symbol=symbol), headers={"User-Agent": "Mozilla/5.0"}
    )
    try:
        with opener(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise PanelError(f"Ticker {symbol} não encontrado na B3.", 404) from exc
        raise PanelError("Fonte de cotações indisponível.", 502) from exc
    except (OSError, ValueError) as exc:
        raise PanelError("Fonte de cotações indisponível.", 502) from exc


def parse_chart(payload: dict) -> tuple[dict, list[tuple[date, float, float]]]:
    """Retorna (meta, [(data, fechamento, volume)]). Linhas sem fechamento são
    descartadas, nunca preenchidas."""
    try:
        result = payload["chart"]["result"][0]
        meta = result["meta"]
        stamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise PanelError("Ticker não encontrado ou sem histórico.", 404) from exc
    offset = timezone(timedelta(seconds=meta.get("gmtoffset", 0)))
    rows = []
    for ts, close, vol in zip(stamps, quote["close"], quote["volume"]):
        if close is None or not math.isfinite(close):
            continue
        day = datetime.fromtimestamp(ts, offset).date()
        rows.append((day, float(close), float(vol or 0)))
    if len(rows) < 2:
        raise PanelError("Histórico insuficiente para este ticker.", 404)
    return meta, rows


def parse_candles(payload: dict) -> list[list]:
    """[[data, abertura, máxima, mínima, fechamento, volume]]. Dias com qualquer
    campo OHLC ausente ou não finito são descartados, nunca preenchidos."""
    try:
        result = payload["chart"]["result"][0]
        stamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
        offset = timezone(timedelta(seconds=result["meta"].get("gmtoffset", 0)))
        columns = [quote[k] for k in ("open", "high", "low", "close")]
    except (KeyError, IndexError, TypeError):
        return []
    vols = quote.get("volume") or [0] * len(stamps)
    out = []
    for ts, o, h, l, c, v in zip(stamps, *columns, vols):
        vals = (o, h, l, c)
        if any(x is None or not math.isfinite(x) for x in vals) or h < max(o, c, l) or l > min(o, c, h):
            continue
        out.append([datetime.fromtimestamp(ts, offset).date().isoformat(), float(o), float(h), float(l), float(c), float(v or 0)])
    return out


def period_return(rows: list, target: date) -> float | None:
    """Retorno do último fechamento em ou antes de ``target`` até o último
    fechamento. None se a série começa depois (sem extrapolar)."""
    if rows[0][0] > target:
        return None
    base = next(c for d, c, _ in reversed(rows) if d <= target)
    return rows[-1][1] / base - 1


def returns(rows: list) -> dict[str, float | None]:
    last = rows[-1][0]

    def back(months: int) -> date:
        y, m = divmod(last.year * 12 + last.month - 1 - months, 12)
        day = min(last.day, 28)
        return date(y, m + 1, day)

    return {
        "1M": period_return(rows, back(1)),
        "3M": period_return(rows, back(3)),
        "YTD": period_return(rows, date(last.year - 1, 12, 31)),
        "1Y": period_return(rows, back(12)),
        "3Y": period_return(rows, back(36)),
        "5Y": period_return(rows, back(60)),
    }


def sma(values: list[float], n: int) -> float | None:
    return sum(values[-n:]) / n if len(values) >= n else None


def rsi(values: list[float], n: int = 14) -> float | None:
    """RSI de Wilder."""
    if len(values) <= n:
        return None
    deltas = [b - a for a, b in zip(values, values[1:])]
    gain = sum(max(d, 0) for d in deltas[:n]) / n
    loss = sum(max(-d, 0) for d in deltas[:n]) / n
    for d in deltas[n:]:
        gain = (gain * (n - 1) + max(d, 0)) / n
        loss = (loss * (n - 1) + max(-d, 0)) / n
    if loss == 0:
        return 100.0
    return 100 - 100 / (1 + gain / loss)


def technical_signal(closes: list[float]) -> dict:
    """Heurística simples e transparente (não replica o TradingView):
    votos ±1 de preço vs SMA20/50/200, SMA50 vs SMA200 e RSI14 vs 50."""
    price = closes[-1]
    votes: dict[str, int] = {}
    for n in (20, 50, 200):
        avg = sma(closes, n)
        if avg is not None:
            votes[f"Preço vs SMA{n}"] = 1 if price > avg else -1
    s50, s200 = sma(closes, 50), sma(closes, 200)
    if s50 is not None and s200 is not None:
        votes["SMA50 vs SMA200"] = 1 if s50 > s200 else -1
    r = rsi(closes)
    if r is not None:
        votes["RSI14 vs 50"] = 1 if r > 50 else -1
    score = sum(votes.values()) / len(votes) if votes else 0.0
    label = "Viés de alta" if score > 0.2 else "Viés de baixa" if score < -0.2 else "Neutro"
    return {"score": score, "label": label, "votes": votes, "rsi14": r}


def build_panel(symbol: str, payload: dict,
                fundamentals_fetcher: Callable | None = None) -> dict:
    meta, rows = parse_chart(payload)
    closes = [c for _, c, _ in rows]
    prev = closes[-2]
    vols = [v for _, _, v in rows]
    year_rows = [c for d, c, _ in rows if d > rows[-1][0] - timedelta(days=365)]
    return {
        "symbol": symbol,
        "name": meta.get("longName") or meta.get("shortName") or symbol,
        "exchange": meta.get("fullExchangeName"),
        "currency": meta.get("currency", "BRL"),
        "last_date": rows[-1][0].isoformat(),
        "price": closes[-1],
        "change": closes[-1] - prev,
        "change_pct": closes[-1] / prev - 1,
        "volume": vols[-1],
        "volume_avg_30d": sum(vols[-30:]) / len(vols[-30:]),
        "high_52w": max(year_rows),
        "low_52w": min(year_rows),
        "returns": returns(rows),
        "signal": technical_signal(closes),
        "series": [[d.isoformat(), c] for d, c, _ in rows],
        "candles": parse_candles(payload),
        "fundamentals": resolve_fundamentals(symbol, fundamentals_fetcher),
        "source": "Yahoo Finance (não oficial); candles diários OHLC, sem ajuste de proventos",
        "disclaimer": "Informativo. Não alimenta o motor nem valida desempenho na B3.",
    }


def load_fundamentals(symbol: str) -> dict | None:
    """Transcrição manual local (fallback); marcada com origin="manual"."""
    path = DATA_DIR / f"{symbol}.json"
    if not path.is_file():
        return None
    return {**json.loads(path.read_text(encoding="utf-8")), "origin": "manual"}


def resolve_fundamentals(symbol: str, fetcher: Callable | None = None) -> dict | None:
    """brapi primeiro; se indisponível ou sem dados, o arquivo manual (se houver)."""
    from qtre.panel.fundamentals import fetch_brapi, get_fundamentals
    return get_fundamentals(symbol, fetcher or fetch_brapi) or load_fundamentals(symbol)


def get_panel(raw_symbol: str, fetcher: Callable = fetch_chart,
              fundamentals_fetcher: Callable | None = None) -> dict:
    symbol = normalize_symbol(raw_symbol)
    hit = _cache.get(symbol)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    panel = build_panel(symbol, fetcher(symbol), fundamentals_fetcher)
    _cache[symbol] = (time.monotonic(), panel)
    return panel
