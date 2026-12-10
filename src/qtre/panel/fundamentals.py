"""Fundamentos por ticker via brapi.dev (agregador de terceiros, informativo).

Não alimenta o motor. Os dados não trazem ``available_at`` por registro e a
origem (CVM/B3) não é auditada aqui: não usar em decisões simuladas. Valores
ausentes viram "-", nunca zero; grupos sem nenhum dado são omitidos.
"""

from __future__ import annotations

import json
import math
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Callable

BRAPI_URL = (
    "https://brapi.dev/api/quote/{symbol}"
    "?fundamental=true&modules=defaultKeyStatistics,financialData,summaryProfile"
)
CACHE_SECONDS = 3600
TIMEOUT_SECONDS = 8
_cache: dict[str, tuple[float, dict]] = {}


def fetch_brapi(symbol: str, opener: Callable = urllib.request.urlopen,
                token: str | None = None) -> dict:
    """``symbol`` deve ter sido validado por ``market.normalize_symbol``."""
    headers = {"User-Agent": "qtre-panel"}
    token = token if token is not None else os.environ.get("BRAPI_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BRAPI_URL.format(symbol=symbol), headers=headers)
    try:
        with opener(req, timeout=TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read())
    except (OSError, ValueError):  # HTTPError e URLError herdam de OSError
        return {}


def _num(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _pt(value: float, decimals: int) -> str:
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _plain(value, decimals: int = 2) -> str:
    n = _num(value)
    return "-" if n is None else _pt(n, decimals)


def _pct(value) -> str:
    n = _num(value)
    return "-" if n is None else f"{_pt(n * 100, 2)}%"


def _brl(value) -> str:
    n = _num(value)
    if n is None:
        return "-"
    for limit, suffix in ((1e12, "tri"), (1e9, "bi"), (1e6, "mi")):
        if abs(n) >= limit:
            return f"R$ {_pt(n / limit, 2)} {suffix}"
    return f"R$ {_pt(n, 2)}"


def _int(value) -> str:
    n = _num(value)
    return "-" if n is None else _pt(n, 0)


def _text(value) -> str:
    return value.strip() if isinstance(value, str) and value.strip() else "-"


def _net_debt_ebitda(fin: dict) -> str:
    debt, cash, ebitda = _num(fin.get("totalDebt")), _num(fin.get("totalCash")), _num(fin.get("ebitda"))
    if debt is None or cash is None or ebitda is None or ebitda <= 0:
        return "-"
    return _pt((debt - cash) / ebitda, 2)


def parse_brapi(payload: dict, captured_at: datetime) -> dict | None:
    try:
        row = payload["results"][0]
    except (KeyError, IndexError, TypeError):
        return None
    if not isinstance(row, dict):
        return None
    prof = row.get("summaryProfile") or {}
    fin = row.get("financialData") or {}
    stat = row.get("defaultKeyStatistics") or {}
    groups = [
        ("Valuation", [
            ("P/L", _plain(row.get("priceEarnings"))), ("LPA", _plain(row.get("earningsPerShare"))),
            ("P/VP", _plain(stat.get("priceToBook"))), ("VPA", _plain(stat.get("bookValue"))),
            ("EV/EBITDA", _plain(stat.get("enterpriseToEbitda"))),
            ("EV/Receita", _plain(stat.get("enterpriseToRevenue"))),
            ("PEG Ratio", _plain(stat.get("pegRatio"))), ("D.Y", _pct(stat.get("yield"))),
            ("Valor de mercado", _brl(row.get("marketCap"))),
            ("Enterprise value", _brl(stat.get("enterpriseValue")))]),
        ("Endividamento", [
            ("Dív. Bruta/PL", _plain(fin.get("debtToEquity"))),
            ("Dív. Líquida/EBITDA", _net_debt_ebitda(fin)),
            ("Liq. Corrente", _plain(fin.get("currentRatio"))), ("Liq. Seca", _plain(fin.get("quickRatio"))),
            ("Dívida bruta", _brl(fin.get("totalDebt"))), ("Caixa", _brl(fin.get("totalCash")))]),
        ("Eficiência", [
            ("M. Bruta", _pct(fin.get("grossMargins"))), ("M. EBITDA", _pct(fin.get("ebitdaMargins"))),
            ("M. Operacional", _pct(fin.get("operatingMargins"))),
            ("M. Líquida", _pct(fin.get("profitMargins")))]),
        ("Rentabilidade", [
            ("ROE", _pct(fin.get("returnOnEquity"))), ("ROA", _pct(fin.get("returnOnAssets"))),
            ("ROIC", _pct(fin.get("returnOnInvestedCapital")))]),
        ("Crescimento", [
            ("Receita (crescimento)", _pct(fin.get("revenueGrowth"))),
            ("Lucro (crescimento)", _pct(fin.get("earningsGrowth"))),
            ("Receita (crescimento anual)", _pct(fin.get("revenueGrowthAnnual"))),
            ("Lucro (crescimento anual)", _pct(fin.get("earningsGrowthAnnual")))]),
        ("Empresa", [
            ("Razão social", _text(row.get("longName"))), ("Setor", _text(prof.get("sectorDisp"))),
            ("Segmento", _text(prof.get("industryDisp"))), ("Listagem", _text(prof.get("listingSegment"))),
            ("CNPJ", _text(prof.get("cnpj"))), ("Funcionários", _int(prof.get("fullTimeEmployees"))),
            ("Ações em circulação", _int(stat.get("sharesOutstanding"))),
            ("Último balanço", _text(stat.get("mostRecentQuarter")))]),
    ]
    kept = [{"title": title, "items": [[k, v] for k, v in items]}
            for title, items in groups if any(v != "-" for _, v in items)]
    if not kept:
        return None
    return {
        "origin": "brapi",
        "source": "brapi.dev (agregador de terceiros; origem dos dados não auditada)",
        "captured_at": captured_at.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "note": ("Sem available_at por registro; último balanço informado pela fonte: "
                 f"{_text(stat.get('mostRecentQuarter'))}. Definições de crescimento e "
                 "dívida conforme a fonte. Informativo: não alimenta o motor."),
        "groups": kept,
    }


def get_fundamentals(symbol: str, fetcher: Callable = fetch_brapi,
                     now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> dict | None:
    hit = _cache.get(symbol)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    try:
        data = parse_brapi(fetcher(symbol), now())
    except Exception:  # fundamentos nunca podem derrubar o painel de preços
        data = None
    if data is not None:
        _cache[symbol] = (time.monotonic(), data)
    return data
