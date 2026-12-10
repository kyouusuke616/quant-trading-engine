"use client";
import { Q, canvasFont } from "@/lib/theme";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { indexFromX, stepIndex } from "@/lib/chart";

/** [data, abertura, máxima, mínima, fechamento, volume] */
export type Candle = [string, number, number, number, number, number];

/** Candlestick em canvas (estilo TradingView): corpo abertura→fechamento, pavio mín→máx, volume ao fundo. */
export function CandleChart({
  candles,
  format,
  height = 320,
}: {
  candles: Candle[];
  format: (v: number) => string;
  height?: number;
}) {
  const t = useTranslations("chart");
  const ref = useRef<HTMLCanvasElement>(null),
    tipId = useId();
  const [hover, setHover] = useState<number | null>(null);
  const PAD = 60,
    VOL_H = 0.18;

  const draw = useCallback(() => {
    const cv = ref.current;
    if (!cv || candles.length < 1) return;
    const dpr = window.devicePixelRatio || 1,
      W = cv.clientWidth,
      H = height;
    cv.width = W * dpr;
    cv.height = H * dpr;
    const g = cv.getContext("2d");
    if (!g) return;
    g.scale(dpr, dpr);
    const lo = Math.min(...candles.map((c) => c[3])),
      hi = Math.max(...candles.map((c) => c[2]));
    const vmax = Math.max(...candles.map((c) => c[5]), 1);
    const plotW = W - PAD - 4,
      step = plotW / candles.length,
      bw = Math.max(1, Math.min(14, step * 0.7));
    const priceH = H - 16 - H * VOL_H - 8;
    const X = (i: number) => 4 + (i + 0.5) * step;
    const Y = (v: number) => 8 + priceH - ((v - lo) / (hi - lo || 1)) * priceH;
    g.font = `12px ${canvasFont()}`;
    g.textAlign = "right";
    for (let k = 0; k < 5; k++) {
      const v = lo + ((hi - lo) * k) / 4,
        y = Y(v);
      g.strokeStyle = Q.line;
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(0, y);
      g.lineTo(W - PAD, y);
      g.stroke();
      g.fillStyle = Q.text3;
      g.fillText(format(v), W, y + 4);
    }
    candles.forEach(([, o, h, l, c, v], i) => {
      const up = c >= o,
        col = up ? Q.pos : Q.neg,
        x = X(i);
      g.fillStyle = col;
      g.strokeStyle = col;
      g.lineWidth = 1;
      g.globalAlpha = 0.3;
      g.fillRect(x - bw / 2, H - 4 - (v / vmax) * H * VOL_H, bw, (v / vmax) * H * VOL_H);
      g.globalAlpha = 1;
      g.beginPath();
      g.moveTo(x, Y(h));
      g.lineTo(x, Y(l));
      g.stroke();
      const by = Math.min(Y(o), Y(c)),
        bh = Math.max(1, Math.abs(Y(o) - Y(c)));
      // alta = corpo preenchido; baixa = corpo vazado (forma, não só cor)
      if (up) g.fillRect(x - bw / 2, by, bw, bh);
      else g.strokeRect(x - bw / 2 + 0.5, by + 0.5, Math.max(1, bw - 1), Math.max(1, bh - 1));
    });
    if (hover != null) {
      g.strokeStyle = Q.text3;
      g.setLineDash([3, 3]);
      g.beginPath();
      g.moveTo(X(hover), 0);
      g.lineTo(X(hover), H);
      g.stroke();
      g.setLineDash([]);
    }
  }, [candles, format, height, hover]);

  useEffect(() => {
    draw();
    addEventListener("resize", draw);
    void document.fonts?.ready.then(draw);
    return () => removeEventListener("resize", draw);
  }, [draw]);

  const hc = hover != null ? candles[hover] : undefined;
  return (
    <div>
      <canvas
        ref={ref}
        style={{ width: "100%", height, display: "block", touchAction: "pan-y" }}
        height={height}
        role="img"
        tabIndex={0}
        aria-label={t("candleLabel", {
          n: candles.length,
          from: candles[0]?.[0] ?? "",
          to: candles[candles.length - 1]?.[0] ?? "",
        })}
        aria-describedby={tipId}
        className="rounded-md focus-visible:outline-2 focus-visible:outline-ac"
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(indexFromX(e.clientX - r.left, r.width, candles.length, "floor"));
        }}
        onPointerDown={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(indexFromX(e.clientX - r.left, r.width, candles.length, "floor"));
        }}
        onPointerLeave={(e) => {
          if (e.pointerType === "mouse") setHover(null);
        }}
        onKeyDown={(e) => {
          const i = stepIndex(hover, e.key, candles.length);
          if (i != null) {
            e.preventDefault();
            setHover(i);
          } else if (e.key === "Escape") setHover(null);
        }}
        onBlur={() => setHover(null)}
        data-testid="candle-chart"
      />
      <div id={tipId} aria-live="polite" className="min-h-[18px] text-sm text-mut" data-testid="chart-tip">
        {hc
          ? `${hc[0]} · ${t("open")} ${format(hc[1])} · ${t("high")} ${format(hc[2])} · ${t("low")} ${format(hc[3])} · ${t("close")} ${format(hc[4])}`
          : t("hover")}
      </div>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-mut" data-testid="candle-legend">
        <span>
          <span aria-hidden="true" className="mr-1.5 inline-block size-2.5 bg-up align-middle" />
          {t("candleUp")}
        </span>
        <span>
          <span aria-hidden="true" className="mr-1.5 inline-block size-2.5 border border-dn align-middle" />
          {t("candleDown")}
        </span>
      </div>
    </div>
  );
}
