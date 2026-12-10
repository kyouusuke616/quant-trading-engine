"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

/** [data, abertura, máxima, mínima, fechamento, volume] */
export type Candle = [string, number, number, number, number, number];

/** Candlestick em canvas (estilo TradingView): corpo abertura→fechamento, pavio mín→máx, volume ao fundo. */
export function CandleChart({ candles, format, height = 320 }: { candles: Candle[]; format: (v: number) => string; height?: number }) {
  const t = useTranslations("chart");
  const ref = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const PAD = 60, VOL_H = 0.18;

  const draw = useCallback(() => {
    const cv = ref.current; if (!cv || candles.length < 1) return;
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = height;
    cv.width = W * dpr; cv.height = H * dpr;
    const g = cv.getContext("2d"); if (!g) return; g.scale(dpr, dpr);
    const lo = Math.min(...candles.map((c) => c[3])), hi = Math.max(...candles.map((c) => c[2]));
    const vmax = Math.max(...candles.map((c) => c[5]), 1);
    const plotW = W - PAD - 4, step = plotW / candles.length, bw = Math.max(1, Math.min(14, step * 0.7));
    const priceH = H - 16 - H * VOL_H - 8;
    const X = (i: number) => 4 + (i + 0.5) * step;
    const Y = (v: number) => 8 + priceH - ((v - lo) / (hi - lo || 1)) * priceH;
    g.font = "11px system-ui"; g.textAlign = "right";
    for (let k = 0; k < 5; k++) { const v = lo + ((hi - lo) * k) / 4, y = Y(v);
      g.strokeStyle = "#222831"; g.lineWidth = 1; g.beginPath(); g.moveTo(0, y); g.lineTo(W - PAD, y); g.stroke();
      g.fillStyle = "#8b929a"; g.fillText(format(v), W, y + 4); }
    candles.forEach(([, o, h, l, c, v], i) => {
      const up = c >= o, col = up ? "#22c08a" : "#f0475a", x = X(i);
      g.fillStyle = col; g.strokeStyle = col; g.lineWidth = 1;
      g.globalAlpha = 0.3; g.fillRect(x - bw / 2, H - 4 - (v / vmax) * H * VOL_H, bw, (v / vmax) * H * VOL_H); g.globalAlpha = 1;
      g.beginPath(); g.moveTo(x, Y(h)); g.lineTo(x, Y(l)); g.stroke();
      g.fillRect(x - bw / 2, Math.min(Y(o), Y(c)), bw, Math.max(1, Math.abs(Y(o) - Y(c))));
    });
    if (hover != null) { g.strokeStyle = "#8b929a"; g.setLineDash([3, 3]);
      g.beginPath(); g.moveTo(X(hover), 0); g.lineTo(X(hover), H); g.stroke(); g.setLineDash([]); }
  }, [candles, format, height, hover]);

  useEffect(() => { draw(); addEventListener("resize", draw); return () => removeEventListener("resize", draw); }, [draw]);

  const hc = hover != null ? candles[hover] : undefined;
  return (
    <div>
      <canvas ref={ref} style={{ width: "100%", height, display: "block" }} height={height}
        onMouseMove={(e) => { const r = e.currentTarget.getBoundingClientRect();
          const i = Math.floor(((e.clientX - r.left - 4) / (r.width - PAD - 4)) * candles.length);
          setHover(Math.max(0, Math.min(candles.length - 1, i))); }}
        onMouseLeave={() => setHover(null)} data-testid="candle-chart" />
      <div className="h-[18px] text-[13px] text-mut" data-testid="chart-tip">
        {hc ? `${hc[0]} · ${t("open")} ${format(hc[1])} · ${t("high")} ${format(hc[2])} · ${t("low")} ${format(hc[3])} · ${t("close")} ${format(hc[4])}` : t("hover")}
      </div>
    </div>
  );
}
