"""Dependency-free SVG charts: equity curve, drawdown, gross vs. net NAV."""

from decimal import Decimal
from html import escape
from pathlib import Path

from qtre.validation.metrics import MetricsError, _navs, drawdown_series

W, H, M = 640, 320, 48
COLORS = ("#1f77b4", "#d62728")


def _svg(title: str, series: dict, y_label: str) -> str:
    lines = {name: [float(v) for v in values] for name, values in series.items()}
    n = max(len(v) for v in lines.values())
    lo = min(min(v) for v in lines.values())
    hi = max(max(v) for v in lines.values())
    span = (hi - lo) or 1.0
    paths = []
    for i, (name, values) in enumerate(lines.items()):
        pts = " ".join(f"{M + (W - 2 * M) * k / max(n - 1, 1):.2f},"
                       f"{H - M - (H - 2 * M) * (v - lo) / span:.2f}" for k, v in enumerate(values))
        paths.append(f'<polyline fill="none" stroke="{COLORS[i % 2]}" stroke-width="2" points="{pts}"/>'
                     f'<text x="{M + 8}" y="{M + 16 * (i + 1)}" fill="{COLORS[i % 2]}" font-size="12">{escape(name)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<rect width="100%" height="100%" fill="white"/>'
            f'<text x="{M}" y="20" font-size="14">{escape(title)} (synthetic, n={n})</text>'
            f'<text x="4" y="{H // 2}" font-size="11">{escape(y_label)}</text>'
            f'<text x="{M}" y="{H - M + 14}" font-size="10">min {lo:.4g}</text>'
            f'<text x="{M}" y="{M - 6}" font-size="10">max {hi:.4g}</text>'
            f'<line x1="{M}" y1="{H - M}" x2="{W - M}" y2="{H - M}" stroke="#888"/>'
            f'<line x1="{M}" y1="{M}" x2="{M}" y2="{H - M}" stroke="#888"/>{"".join(paths)}</svg>')


def equity_curve_svg(nav) -> str:
    """Return an SVG line chart of net NAV marks."""
    return _svg("Equity curve (net NAV, BRL)", {"net NAV": _navs(nav)}, "BRL")


def drawdown_svg(nav) -> str:
    """Return an SVG line chart of drawdown from the running NAV peak."""
    return _svg("Drawdown", {"drawdown": drawdown_series(nav)}, "fraction")


def gross_vs_net_svg(net_nav, costs_cumulative) -> str:
    """Gross NAV = net NAV + cumulative costs paid up to each mark."""
    net = _navs(net_nav)
    costs = [Decimal(str(c)) for c in costs_cumulative]
    if len(costs) != len(net) or any(c < 0 for c in costs):
        raise MetricsError("costs must align with NAV and be non-negative")
    return _svg("Gross vs. net NAV (BRL)", {"gross": [a + c for a, c in zip(net, costs)], "net": net}, "BRL")


def write_charts(directory, nav) -> list[Path]:
    """Write equity_curve.svg and drawdown.svg into ``directory`` and return their paths."""
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    out = []
    for name, svg in (("equity_curve.svg", equity_curve_svg(nav)), ("drawdown.svg", drawdown_svg(nav))):
        (root / name).write_text(svg, encoding="utf-8")
        out.append(root / name)
    return out
