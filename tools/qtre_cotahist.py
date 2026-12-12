"""Convert COTAHIST annual files to flagged CSV + manifest (outputs stay out of Git)."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from qtre.data.cotahist_full import iter_full

COLUMNS = ["session", "bdi_code", "ticker", "market_type", "short_name", "specification",
           "currency", "open", "high", "low", "average", "close", "best_bid", "best_ask",
           "trades", "volume_shares", "volume_brl", "quote_factor", "isin", "source_line", "flags"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default="data/b3/cotahist")
    ap.add_argument("--output", default="data/b3/cotahist/csv")
    args = ap.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for z in sorted(Path(args.input).glob("COTAHIST_A*.zip")):
        summary: list = []
        target = out / (z.stem + ".csv")
        with target.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(COLUMNS)
            for b in iter_full(z, summary):
                w.writerow([b.session.isoformat(), b.bdi_code, b.ticker, b.market_type,
                            b.short_name, b.specification, b.currency,
                            *("" if v is None else v for v in (b.open, b.high, b.low, b.average, b.close, b.best_bid, b.best_ask)),
                            b.trades, b.volume_shares, b.volume_brl, b.quote_factor, b.isin,
                            b.source_line, "|".join(b.flags)])
        s = summary[0]
        manifest[z.name] = {
            "source_sha256": s.sha256, "header_generated_on": s.header.generated_on.isoformat(),
            "records": s.records, "trailer_count": s.trailer_count,
            "trailer_convention": s.trailer_convention,
            "flag_counts": dict(s.flag_counts), "market_counts": dict(s.market_counts),
            "quote_factor_counts": {str(k): v for k, v in s.factor_counts.items()},
        }
        print(z.name, s.records, s.trailer_convention, dict(s.flag_counts), flush=True)
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
