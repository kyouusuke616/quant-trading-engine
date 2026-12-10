"""Build the three REPORT.md figures from persisted synthetic F2 artifacts.

Reads only ``examples/f2_cost_sensitivity_v1`` (already audited and replayed).
Incomplete NAV marks are drawn as gaps, never as zero or forward-filled values.
Standard library only.
"""

from __future__ import annotations

import json
from decimal import Decimal
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/f2_cost_sensitivity_v1"
OUT = ROOT / "report/figures"
W, H, L, R, T, B = 720, 360, 64, 24, 40, 56
PALETTE = ("#1f77b4", "#d62728", "#2ca02c")
NOTE = "SYNTHETIC fixture (5 fictitious assets, 4 decisions): mechanics only, no B3 evidence"


def load_nav(run: str) -> list[tuple[str, Decimal | None]]:
    rows = (json.loads(x) for x in (SOURCE / run / "nav.jsonl").read_text().splitlines())
    return [(r["session"], None if r["nav_brl"] is None else Decimal(r["nav_brl"])) for r in rows]


def frame(title: str, body: str, y_lo: float, y_hi: float, y_label: str) -> str:
    ticks = "".join(
        f'<line x1="{L}" x2="{W - R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e5e5e5"/>'
        f'<text x="{L - 6}" y="{y + 4:.1f}" font-size="11" text-anchor="end">{v:,.0f}</text>'
        for v in [y_lo + (y_hi - y_lo) * k / 4 for k in range(5)]
        for y in [H - B - (H - T - B) * (v - y_lo) / (y_hi - y_lo)]
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="sans-serif"><rect width="100%" height="100%" fill="white"/>'
        f'<text x="{L}" y="18" font-size="14" font-weight="bold">{escape(title)}</text>'
        f'<text x="{L}" y="32" font-size="10" fill="#a33">{escape(NOTE)}</text>'
        f'<text x="14" y="{H // 2}" font-size="11" transform="rotate(-90 14 {H // 2})">{escape(y_label)}</text>'
        f"{ticks}{body}</svg>"
    )


def fig_nav() -> str:
    series = {
        "momentum (base costs)": load_nav("momentum-base"),
        "equal_weight (base costs)": load_nav("equal_weight-base"),
        "cash control": load_nav("cash-base"),
    }
    values = [float(v) for s in series.values() for _, v in s if v is not None]
    lo, hi = min(values) - 50, max(values) + 50
    n = len(next(iter(series.values())))
    body, legend = [], []
    for i, (name, rows) in enumerate(series.items()):
        dash = ' stroke-dasharray="6 3"' if i == 1 else ""
        seg: list[str] = []
        for k, (_, v) in enumerate(rows + [("", None)]):
            if v is not None:
                x = L + (W - L - R) * k / (n - 1)
                y = H - B - (H - T - B) * (float(v) - lo) / (hi - lo)
                seg.append(f"{x:.1f},{y:.1f}")
            elif seg:
                body.append(
                    f'<polyline fill="none" stroke="{PALETTE[i]}" stroke-width="2"{dash} points="{" ".join(seg)}"/>'
                )
                seg = []
        legend.append(
            f'<text x="{L + 8}" y="{T + 16 + 14 * i}" font-size="11" fill="{PALETTE[i]}">{escape(name)}</text>'
        )
    gaps = [k for k, (_, v) in enumerate(series["momentum (base costs)"]) if v is None]
    for k in gaps:
        x = L + (W - L - R) * k / (n - 1)
        body.append(
            f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{T}" y2="{H - B}" stroke="#999" stroke-dasharray="2 3"/>'
            f'<text x="{x + 4:.1f}" y="{H - B - 6}" font-size="10" fill="#555">NAV_INCOMPLETO (no mark, not zero)</text>'
        )
    first, last = series["cash control"][0][0], series["cash control"][-1][0]
    body.append(
        f'<text x="{L}" y="{H - 22}" font-size="11">{first}</text>'
        f'<text x="{W - R}" y="{H - 22}" font-size="11" text-anchor="end">{last}</text>'
        f'<text x="{W // 2}" y="{H - 8}" font-size="11" text-anchor="middle">session (66 marks)</text>'
    )
    return frame("Figure 1 — NAV per session", "".join(body + legend), lo, hi, "NAV (BRL)")


def fig_costs() -> str:
    report = json.loads((SOURCE / "sensitivity.json").read_text())
    runs = report["runs"]
    scen = ("zero", "base", "high")
    strategies = ("momentum", "equal_weight")
    data = {s: [Decimal(runs[s][c]["costs_brl"]["total"]) for c in scen] for s in strategies}
    hi = float(max(v for vs in data.values() for v in vs)) * 1.15
    gw = (W - L - R) / 3
    body = []
    for j, c in enumerate(scen):
        for i, s in enumerate(strategies):
            v = float(data[s][j])
            bw = gw / 3
            x = L + gw * j + bw * (0.5 + i)
            h = (H - T - B) * v / hi
            fills = runs[s][c]["fills"]
            body.append(
                f'<rect x="{x:.1f}" y="{H - B - h:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{PALETTE[i]}"/>'
                f'<text x="{x + bw / 2:.1f}" y="{H - B - h - 4:.1f}" font-size="10" text-anchor="middle">{v:.2f} ({fills} fills)</text>'
            )
        b = report["scenarios_bps"][c]
        body.append(
            f'<text x="{L + gw * (j + 0.5):.1f}" y="{H - 30}" font-size="11" text-anchor="middle">{c}: spread {b["half_spread"]} / slip {b["slippage"]} / fee {b["fees"]} bps</text>'
        )
    body.append(
        f'<text x="{L + 8}" y="{T + 16}" font-size="11" fill="{PALETTE[0]}">momentum</text>'
        f'<text x="{L + 8}" y="{T + 30}" font-size="11" fill="{PALETTE[1]}">equal_weight</text>'
        f'<text x="{W // 2}" y="{H - 10}" font-size="10" text-anchor="middle">identical bars: momentum and equal_weight selected the same names on this fixture</text>'
    )
    return frame(
        "Figure 2 — total execution cost by scenario", "".join(body), 0, hi, "total cost (BRL)"
    )


def fig_final_nav() -> str:
    report = json.loads((SOURCE / "sensitivity.json").read_text())["runs"]
    scen = ("zero", "base", "high")
    vals = {s: float(Decimal(report["momentum"][s]["final_nav_brl"])) for s in scen}
    cash = float(Decimal(report["cash"]["base"]["final_nav_brl"]))
    lo, hi = min(min(vals.values()), cash) - 100, max(max(vals.values()), cash) + 100
    gw = (W - L - R) / 3
    body = []
    for j, s in enumerate(scen):
        bw = gw / 2
        x = L + gw * j + bw / 2
        y = H - B - (H - T - B) * (vals[s] - lo) / (hi - lo)
        body.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{H - B - y:.1f}" fill="{PALETTE[0]}"/>'
            f'<text x="{x + bw / 2:.1f}" y="{y - 4:.1f}" font-size="11" text-anchor="middle">{vals[s]:,.2f}</text>'
            f'<text x="{x + bw / 2:.1f}" y="{H - 38}" font-size="11" text-anchor="middle">{s}</text>'
        )
    yc = H - B - (H - T - B) * (cash - lo) / (hi - lo)
    body.append(
        f'<line x1="{L}" x2="{W - R}" y1="{yc:.1f}" y2="{yc:.1f}" stroke="{PALETTE[1]}" stroke-dasharray="5 3"/>'
        f'<text x="{L + 8}" y="{yc - 5:.1f}" font-size="11" fill="{PALETTE[1]}">cash control {cash:,.2f}</text>'
        f'<text x="{W // 2}" y="{H - 10}" font-size="10" text-anchor="middle">fills differ across scenarios (NOT_COMPARABLE_EXECUTION_CHANGED): not a monotonic cost curve; axis does not start at 0</text>'
    )
    return frame(
        "Figure 3 — final NAV of momentum by cost scenario",
        "".join(body),
        lo,
        hi,
        "final NAV (BRL)",
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, svg in (
        ("fig1_nav.svg", fig_nav()),
        ("fig2_costs.svg", fig_costs()),
        ("fig3_final_nav.svg", fig_final_nav()),
    ):
        (OUT / name).write_text(svg, encoding="utf-8")
        print(OUT / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
