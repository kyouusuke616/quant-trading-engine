import { Q } from "@/lib/theme";
import type { Signal } from "@/lib/types";

const COLORS = [Q.neg, "#a5544f", Q.text3, "#4a86bd", Q.accent];
const CX = 100,
  CY = 100,
  R = 80;
const pt = (a: number, r: number): [number, number] => [CX + r * Math.cos(a), CY - r * Math.sin(a)];

export function Gauge({ signal }: { signal: Signal }) {
  const [nx, ny] = pt(Math.PI / 2 - (signal.score * Math.PI) / 2, 66);
  return (
    <svg viewBox="0 0 200 120" role="img" aria-label={`score ${signal.score.toFixed(2)}`}>
      {COLORS.map((c, i) => {
        const [x0, y0] = pt(Math.PI - (i * Math.PI) / 5 - 0.04, R),
          [x1, y1] = pt(Math.PI - ((i + 1) * Math.PI) / 5 + 0.04, R);
        return <path key={c} d={`M${x0},${y0} A${R},${R} 0 0 1 ${x1},${y1}`} stroke={c} strokeWidth={7} fill="none" />;
      })}
      <line x1={CX} y1={CY} x2={nx} y2={ny} stroke={Q.text1} strokeWidth={3} strokeLinecap="round" />
    </svg>
  );
}
