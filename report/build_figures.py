"""Build report figures from the persisted synthetic F2 cost runs (stdlib only)."""

import sys
from decimal import Decimal
from html import escape
from pathlib import Path

from qtre.validation.comparative_report import read_comparative_report

SCENARIOS = ("zero", "base", "high")
STRATEGIES = ("momentum", "equal_weight", "cash")
COLORS = {"momentum": "#1f77b4", "equal_weight": "#2ca02c", "cash": "#7f7f7f"}
W, H, M = 640, 340, 56


def _bars(title: str, unit: str, values: dict, floor: Decimal | None = None) -> str:
    """Grouped bars: one group per scenario, one bar per strategy (exact Decimal inputs)."""
    flat = [v for per in values.values() for v in per.values()]
    lo = floor if floor is not None else Decimal(0)
    hi = max(flat)
    span = float(hi - lo) or 1.0
    gw = (W - 2 * M) / len(SCENARIOS)
    bw = gw / (len(STRATEGIES) + 1)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="{M}" y="20" font-size="14">{escape(title)} (SYNTHETIC, n=4 decisions)</text>',
           f'<text x="{M}" y="{M - 8}" font-size="10">max {escape(f"{hi:,.2f}")} {unit}</text>',
           f'<text x="{M}" y="{H - M + 32}" font-size="10">min axis {escape(f"{lo:,.2f}")} {unit}</text>',
           f'<line x1="{M}" y1="{H - M}" x2="{W - M}" y2="{H - M}" stroke="#888"/>']
    for gi, sc in enumerate(SCENARIOS):
        x0 = M + gi * gw
        out.append(f'<text x="{x0 + gw / 2 - 12:.1f}" y="{H - M + 16}" font-size="12">{sc}</text>')
        for si, st in enumerate(STRATEGIES):
            h = (H - 2 * M) * float(values[st][sc] - lo) / span
            x = x0 + bw * (si + 0.5)
            out.append(f'<rect x="{x:.1f}" y="{H - M - h:.1f}" width="{bw * 0.9:.1f}" height="{max(h, 0.5):.1f}" '
                       f'fill="{COLORS[st]}"/>')
    for i, st in enumerate(STRATEGIES):
        out.append(f'<text x="{W - M - 110}" y="{M + 16 * i}" font-size="12" fill="{COLORS[st]}">{st}</text>')
    out.append("</svg>")
    return "".join(out)


def build(source: str, out_dir: str) -> list[Path]:
    runs = read_comparative_report(source)["runs"]
    costs = {s: {c: Decimal(runs[s][c]["costs_brl"]["total"]) for c in SCENARIOS} for s in STRATEGIES}
    navs = {s: {c: Decimal(runs[s][c]["final_nav_brl"]) for c in SCENARIOS} for s in STRATEGIES}
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    files = {
        "costs_by_scenario.svg": _bars("Total execution costs by scenario", "BRL", costs),
        "final_nav_by_scenario.svg": _bars("Final NAV by scenario (axis starts at 99,000)", "BRL", navs,
                                           floor=Decimal(99000)),
    }
    paths = []
    for name, svg in files.items():
        (root / name).write_text(svg, encoding="utf-8")
        paths.append(root / name)
    return paths


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "examples/f2_cost_sensitivity_v1"
    dst = sys.argv[2] if len(sys.argv) > 2 else "report/figures"
    for p in build(src, dst):
        print(p)
