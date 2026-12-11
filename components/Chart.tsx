"use client";
import { Q } from "@/lib/theme";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { TrendIcon } from "./TrendIcon";
import { axisTicks, indexFromX, stepIndex } from "@/lib/chart";

export type Point = { label: string; value: number | null; extra?: string };

/** Linha em canvas. `value: null` vira lacuna tracejada (NAV_INCOMPLETO), nunca zero. */
export type Compare = { name: string; values: (number | null)[] };

export function Chart({
  points,
  format,
  height = 260,
  name,
  compare,
}: {
  points: Point[];
  format: (v: number) => string;
  height?: number;
  name?: string;
  compare?: Compare;
}) {
  const t = useTranslations("chart");
  const ref = useRef<HTMLCanvasElement>(null),
    tipId = useId();
  const [hover, setHover] = useState<number | null>(null);

  const draw = useCallback(() => {
    const cv = ref.current;
    if (!cv) return;
    const dpr = window.devicePixelRatio || 1,
      W = cv.clientWidth,
      H = height;
    cv.width = W * dpr;
    cv.height = H * dpr;
    const g = cv.getContext("2d");
    if (!g) return;
    g.scale(dpr, dpr);
    const ys = points.map((p) => p.value).filter((v): v is number => v != null);
    if (points.length < 2 || !ys.length) return;
    const cv2 = (compare?.values ?? []).filter((v): v is number => v != null);
    const all = [...ys, ...cv2],
      lo = Math.min(...all),
      hi = Math.max(...all),
      pad = 60;
    const X = (i: number) => (i / (points.length - 1)) * (W - pad - 4) + 4;
    const Y = (v: number) => H - 16 - ((v - lo) / (hi - lo || 1)) * (H - 32);
    const col = ys[ys.length - 1]! >= ys[0]! ? Q.pos : Q.neg;
    g.strokeStyle = Q.line;
    g.fillStyle = Q.text3;
    g.font = `12px ${Q.font}`;
    g.textAlign = "right";
    for (let k = 0; k < 4; k++) {
      const v = lo + ((hi - lo) * k) / 3,
        y = Y(v);
      g.beginPath();
      g.moveTo(0, y);
      g.lineTo(W - pad, y);
      g.stroke();
      g.fillText(format(v), W, y + 4);
    }
    if (compare) {
      g.strokeStyle = Q.text3;
      g.lineWidth = 1.5;
      g.setLineDash([6, 4]);
      g.beginPath();
      let cp = false;
      compare.values.forEach((v, i) => {
        if (v == null || i >= points.length) {
          cp = false;
          return;
        }
        if (cp) g.lineTo(X(i), Y(v));
        else g.moveTo(X(i), Y(v));
        cp = true;
      });
      g.stroke();
      g.setLineDash([]);
    }
    g.strokeStyle = col;
    g.lineWidth = 2;
    g.beginPath();
    let pen = false;
    points.forEach((p, i) => {
      if (p.value == null) {
        pen = false;
        return;
      }
      if (pen) g.lineTo(X(i), Y(p.value));
      else g.moveTo(X(i), Y(p.value));
      pen = true;
    });
    g.stroke();
    points.forEach((p, i) => {
      if (p.value != null) return;
      g.strokeStyle = Q.warn;
      g.lineWidth = 1;
      g.setLineDash([3, 3]);
      g.beginPath();
      g.moveTo(X(i), 0);
      g.lineTo(X(i), H);
      g.stroke();
      g.setLineDash([]);
    });
    g.fillStyle = Q.text3;
    g.font = `12px ${Q.font}`;
    axisTicks(points.length, Math.max(2, Math.floor((W - pad) / 90))).forEach((i, k, a) => {
      g.textAlign = k === 0 ? "left" : k === a.length - 1 ? "right" : "center";
      g.fillText(points[i]!.label.slice(0, 10), k === 0 ? 0 : k === a.length - 1 ? W - pad : X(i), H - 3);
    });
    // marcador de tendência no último ponto: ⌃ alta / ⌄ baixa (forma, não só cor)
    let li = -1;
    points.forEach((p, i) => {
      if (p.value != null) li = i;
    });
    if (li >= 0) {
      const mx = X(li),
        my = Y(points[li]!.value!),
        up = col === Q.pos,
        ty = Math.max(2, Math.min(H - 20, up ? my - 18 : my + 6));
      // chevron (⌃/⌄), mesmo desenho dos ícones Icons8 usados na UI
      g.strokeStyle = col;
      g.lineWidth = 2.5;
      g.lineCap = "round";
      g.lineJoin = "round";
      g.beginPath();
      if (up) {
        g.moveTo(mx - 5, ty + 8);
        g.lineTo(mx, ty + 3);
        g.lineTo(mx + 5, ty + 8);
      } else {
        g.moveTo(mx - 5, ty + 2);
        g.lineTo(mx, ty + 7);
        g.lineTo(mx + 5, ty + 2);
      }
      g.stroke();
    }
    const hp = hover != null ? points[hover] : undefined;
    if (hover != null && hp) {
      g.strokeStyle = Q.text3;
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(X(hover), 0);
      g.lineTo(X(hover), H);
      g.stroke();
      if (hp.value != null) {
        g.fillStyle = col;
        g.beginPath();
        g.arc(X(hover), Y(hp.value), 4, 0, 7);
        g.fill();
      }
    }
  }, [points, format, height, hover, compare]);

  useEffect(() => {
    draw();
    addEventListener("resize", draw);
    return () => removeEventListener("resize", draw);
  }, [draw]);

  const hp = hover != null ? points[hover] : undefined;
  const cvh = hover != null ? (compare?.values[hover] ?? null) : null;
  const trendUp = (() => {
    const v = points.filter((p) => p.value != null);
    return v.length < 2 || v[v.length - 1]!.value! >= v[0]!.value!;
  })();
  const hasGap = points.some((p) => p.value == null);
  return (
    <div>
      <canvas
        ref={ref}
        style={{ width: "100%", height, display: "block", touchAction: "pan-y" }}
        height={height}
        role="img"
        tabIndex={0}
        aria-label={t("lineLabel", {
          n: points.length,
          from: points[0]?.label ?? "",
          to: points[points.length - 1]?.label ?? "",
        })}
        aria-describedby={tipId}
        className="rounded-md focus-visible:outline-2 focus-visible:outline-ac"
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(indexFromX(e.clientX - r.left, r.width, points.length, "round"));
        }}
        onPointerDown={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(indexFromX(e.clientX - r.left, r.width, points.length, "round"));
        }}
        onPointerLeave={(e) => {
          if (e.pointerType === "mouse") setHover(null);
        }}
        onKeyDown={(e) => {
          const i = stepIndex(hover, e.key, points.length);
          if (i != null) {
            e.preventDefault();
            setHover(i);
          } else if (e.key === "Escape") setHover(null);
        }}
        onBlur={() => setHover(null)}
        data-testid="chart"
      />
      <div id={tipId} aria-live="polite" className="min-h-[18px] text-[13px] text-mut" data-testid="chart-tip">
        {hp
          ? `${hp.label} · ${hp.value == null ? t("incomplete") : format(hp.value)}${hp.value == null ? "" : (hp.extra ?? "")}${compare && cvh != null ? ` · ${compare.name} ${format(cvh)}` : ""}`
          : t("hover")}
      </div>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-mut" data-testid="chart-legend">
        <span>
          <TrendIcon dir={trendUp ? "up" : "down"} /> {trendUp ? t("trendUp") : t("trendDown")}
        </span>
        {compare && (
          <span>
            <span
              aria-hidden="true"
              className={`mr-1.5 inline-block w-4 border-t-2 align-middle ${trendUp ? "border-up" : "border-dn"}`}
            />
            {name ?? ""}
          </span>
        )}
        {compare && (
          <span>
            <span
              aria-hidden="true"
              className="mr-1.5 inline-block w-4 border-t-2 border-dashed border-mut align-middle"
            />
            {compare.name}
          </span>
        )}
        {hasGap && (
          <span>
            <span
              aria-hidden="true"
              className="mr-1.5 inline-block w-4 border-t border-dashed border-warn align-middle"
            />
            {t("gapLegend")}
          </span>
        )}
      </div>
    </div>
  );
}
