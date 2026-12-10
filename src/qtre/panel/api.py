"""Camada HTTP-agnóstica do site: cada função devolve ``(status, dict)``.

Somente leitura sobre fixtures sintéticas embutidas. Não altera a lógica do
motor: apenas os parâmetros que ``F1Config`` já aceita, dentro de limites.
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from qtre.backtest import F1Config, run_f1_monthly, run_f2_control
from qtre.data.snapshot import load_snapshot
from qtre.panel.market import PanelError, get_panel
from qtre.reporting import ReplayError, replay_f1, write_f1_run

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "examples"
FIXTURES = {
    "synthetic_f1_monthly_v1": {
        "decisions": ((2025, 1, 31), (2025, 2, 28), (2025, 3, 31)),
    },
}
CONTROLS = ("strategy", "cash", "equal_weight")
LIMITS = {  # nome: (mínimo, máximo)
    "half_spread_bps": (0, 200), "slippage_bps": (0, 200), "fees_bps": (0, 200),
    "max_name_weight": (Decimal("0.01"), 1), "initial_cash": (1000, 10**9),
}
DISCLAIMER = {
    "pt": "Dados sintéticos: demonstra a mecânica do motor, não desempenho na B3.",
    "en": "Synthetic data: demonstrates engine mechanics, not B3 performance.",
}


def _decimal(name: str, value) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise PanelError(f"{name}: informe um número / expected a number.")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise PanelError(f"{name}: número inválido / invalid number.") from exc
    low, high = LIMITS[name]
    if not number.is_finite() or not Decimal(low) <= number <= Decimal(high):
        raise PanelError(f"{name}: fora de [{low}, {high}] / out of range.")
    return number


def _fixture(name: str):
    if name not in FIXTURES:
        raise PanelError("fixture desconhecida / unknown fixture.")
    return load_snapshot(EXAMPLES / f"{name}.json")


def fixtures() -> tuple[int, dict]:
    items = []
    for name, meta in FIXTURES.items():
        snap = _fixture(name)
        items.append({"id": name, "snapshot_hash": snap.content_hash,
                      "decisions": ["-".join(f"{p:02d}" if i else str(p) for i, p in enumerate(d))
                                    for d in meta["decisions"]]})
    defaults = {k: str(v) for k, v in vars(F1Config()).items()
                if k in LIMITS}
    return 200, {"fixtures": items, "controls": CONTROLS, "limits": {
        k: [str(a), str(b)] for k, (a, b) in LIMITS.items()}, "defaults": defaults,
        "disclaimer": DISCLAIMER}


def _rows(rows, drop=("input_keys",)):
    return [{k: (v if isinstance(v, (int, float, bool, type(None))) else str(v))
             for k, v in dict(row).items() if k not in drop} for row in rows]


def simulate(body) -> tuple[int, dict]:
    if not isinstance(body, dict):
        raise PanelError("corpo JSON inválido / invalid JSON body.")
    name = body.get("fixture", "synthetic_f1_monthly_v1")
    control = body.get("control", "strategy")
    count = body.get("n_decisions", 3)
    if control not in CONTROLS:
        raise PanelError("control inválido / invalid control.")
    snapshot = _fixture(name)
    available = FIXTURES[name]["decisions"]
    if type(count) is not int or not 2 <= count <= len(available):
        raise PanelError(f"n_decisions deve estar entre 2 e {len(available)}.")
    base = F1Config()
    values = {k: _decimal(k, body.get(k, str(getattr(base, k)))) for k in LIMITS}
    values["initial_cash"] = values["initial_cash"].quantize(Decimal("0.01"))
    config = F1Config(**values)
    decisions = tuple(datetime(*d, 20, 7, tzinfo=timezone.utc) for d in available[:count])
    try:
        config.validate()
        result = (run_f1_monthly(snapshot, decision_ats=decisions, config=config)
                  if control == "strategy"
                  else run_f2_control(snapshot, decision_ats=decisions, control_id=control, config=config))
    except ValueError as exc:
        raise PanelError(f"parâmetros rejeitados pelo motor: {exc}") from exc
    replay = {"verified": False, "error": None}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_dir = write_f1_run(snapshot, result, Path(tmp) / "run")
            rebuilt = replay_f1(run_dir)
            same = [(r["status"], str(r["nav_brl"])) for r in rebuilt["nav"]] == [(r["status"], str(r["nav_brl"])) for r in result["nav"]]
            replay = {"verified": bool(same), "error": None if same else "NAV diverge / NAV mismatch"}
        except (ReplayError, ValueError, OSError) as exc:
            replay = {"verified": False, "error": str(exc)}
    manifest = result["manifest"]
    nav = [{**{k: (None if row[k] is None else str(row[k])) for k in ("session", "status", "cash_brl", "positions_value_brl",
                                         "nav_brl", "receivable_brl")},
            "missing_marks": list(row["missing_marks"])} for row in result["nav"]]
    return 200, {
        "manifest": {k: manifest[k] for k in ("run_id", "snapshot_hash", "code_hash", "model_id",
                                              "python_version", "decision_at", "config")},
        "control": control, "seeds": None, "seeds_reason": "deterministic / determinístico",
        "nav": nav,
        "nav_incomplete": sum(1 for r in result["nav"] if r["status"] != "COMPLETE"),
        "signals": [{"instrument_id": s.instrument_id, "decision_at": s.decision_at.isoformat(),
                     "score": str(s.score), "eligible": s.eligible, "reason": s.reason}
                    for s in result["signals"]],
        "orders": _rows(result["orders"]), "fills": _rows(result["fills"]),
        "ledger": _rows(result["ledger"]), "replay": replay, "disclaimer": DISCLAIMER,
    }


def ticker(symbol: str) -> tuple[int, dict]:
    panel = dict(get_panel(symbol))
    fund = panel.get("fundamentals")
    if fund and fund.get("origin") == "manual" and os.environ.get("QTRE_SHOW_FUNDAMENTALS") != "1":
        panel["fundamentals"] = None  # transcrição manual de terceiros: off por padrão em público
    return 200, panel


def safe(fn, *args) -> tuple[int, dict]:
    try:
        return fn(*args)
    except PanelError as exc:
        return exc.status, {"error": str(exc)}
