"use client";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { indexFromX, stepIndex } from "@/lib/chart";

export type Point = { label: string; value: number | null; extra?: string };

/** Linha em canvas. `value: null` vira lacuna tracejada (NAV_INCOMPLETO), nunca zero. */
export function Chart({ points, format, height = 260 }: { points: Point[]; format: (v: number) => string; height?: number }) {
  const t = useTranslations("chart");
  const ref = useRef<HTMLCanvasElement>(null), tipId = useId();
  const [hover, setHover] = useState<number | null>(null);

  const draw = useCallback(() => {
    const cv = ref.current; if (!cv) return;
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = height;
    cv.width = W * dpr; cv.height = H * dpr;
    const g = cv.getContext("2d"); if (!g) return; g.scale(dpr, dpr);
    const ys = points.map((p) => p.value).filter((v): v is number => v != null);
    if (points.length < 2 || !ys.length) return;
    const lo = Math.min(...ys), hi = Math.max(...ys), pad = 60;
    const X = (i: number) => (i / (points.length - 1)) * (W - pad - 4) + 4;
    const Y = (v: number) => H - 16 - ((v - lo) / (hi - lo || 1)) * (H - 32);
    const col = ys[ys.length - 1]! >= ys[0]! ? "#22c08a" : "#f0475a";
    g.strokeStyle = "#222831"; g.fillStyle = "#8b929a"; g.font = "11px system-ui"; g.textAlign = "right";
    for (let k = 0; k < 4; k++) { const v = lo + ((hi - lo) * k) / 3, y = Y(v);
      g.beginPath(); g.moveTo(0, y); g.lineTo(W - pad, y); g.stroke(); g.fillText(format(v), W, y + 4); }
    g.strokeStyle = col; g.lineWidth = 2; g.beginPath(); let pen = false;
    points.forEach((p, i) => { if (p.value == null) { pen = false; return; }
      if (pen) g.lineTo(X(i), Y(p.value)); else g.moveTo(X(i), Y(p.value)); pen = true; });
    g.stroke();
    points.forEach((p, i) => { if (p.value != null) return;
      g.strokeStyle = "#e0a030"; g.lineWidth = 1; g.setLineDash([3, 3]);
      g.beginPath(); g.moveTo(X(i), 0); g.lineTo(X(i), H); g.stroke(); g.setLineDash([]); });
    const hp = hover != null ? points[hover] : undefined;
    if (hover != null && hp) {
      g.strokeStyle = "#8b929a"; g.lineWidth = 1; g.beginPath(); g.moveTo(X(hover), 0); g.lineTo(X(hover), H); g.stroke();
      if (hp.value != null) { g.fillStyle = col; g.beginPath(); g.arc(X(hover), Y(hp.value), 4, 0, 7); g.fill(); }
    }
  }, [points, format, height, hover]);

  useEffect(() => { draw(); addEventListener("resize", draw); return () => removeEventListener("resize", draw); }, [draw]);

  const hp = hover != null ? points[hover] : undefined;
  return (
    <div>
      <canvas ref={ref} style={{ width: "100%", height, display: "block", touchAction: "pan-y" }} height={height}
        role="img" tabIndex={0} aria-label={t("lineLabel", { n: points.length, from: points[0]?.label ?? "", to: points[points.length - 1]?.label ?? "" })}
        aria-describedby={tipId} className="rounded-md focus-visible:outline-2 focus-visible:outline-ac"
        onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); setHover(indexFromX(e.clientX - r.left, r.width, points.length, "round")); }}
        onPointerDown={(e) => { const r = e.currentTarget.getBoundingClientRect(); setHover(indexFromX(e.clientX - r.left, r.width, points.length, "round")); }}
        onPointerLeave={(e) => { if (e.pointerType === "mouse") setHover(null); }}
        onKeyDown={(e) => { const i = stepIndex(hover, e.key, points.length); if (i != null) { e.preventDefault(); setHover(i); } else if (e.key === "Escape") setHover(null); }}
        onBlur={() => setHover(null)} data-testid="chart" />
      <div id={tipId} aria-live="polite" className="min-h-[18px] text-[13px] text-mut" data-testid="chart-tip">
        {hp ? `${hp.label} · ${hp.value == null ? t("incomplete") : format(hp.value)}${hp.value == null ? "" : hp.extra ?? ""}` : t("hover")}
      </div>
    </div>
  );
}
