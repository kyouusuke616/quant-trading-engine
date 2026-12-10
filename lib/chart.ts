import type { NavRow } from "./types";

export const CHART_PAD = 60;

/** Índice do ponto sob a coordenada x (px, relativa ao canvas). `snap`: "round" p/ linha (pontos nas pontas), "floor" p/ candles (barras centradas). */
export function indexFromX(x: number, width: number, n: number, snap: "round" | "floor"): number {
  if (n <= 0) return 0;
  const plot = Math.max(1, width - CHART_PAD - 4);
  const raw = snap === "round" ? ((x - 4) / plot) * (n - 1) : ((x - 4) / plot) * n;
  const i = snap === "round" ? Math.round(raw) : Math.floor(raw);
  return Math.max(0, Math.min(n - 1, Number.isFinite(i) ? i : 0));
}

/** Navegação por teclado; devolve null se a tecla não é de navegação. */
export function stepIndex(cur: number | null, key: string, n: number): number | null {
  if (n <= 0) return null;
  const last = n - 1,
    c = cur ?? (key === "ArrowLeft" ? last + 1 : -1);
  switch (key) {
    case "ArrowLeft":
      return Math.max(0, c - 1);
    case "ArrowRight":
      return Math.min(last, c + 1);
    case "PageDown":
      return Math.max(0, (cur ?? last) - 10);
    case "PageUp":
      return Math.min(last, (cur ?? 0) + 10);
    case "Home":
      return 0;
    case "End":
      return last;
    default:
      return null;
  }
}

export type NavSummary = { first: number; last: number; ret: number; incomplete: number; sessions: number } | null;

/** Resumo do NAV. Sessões com NAV nulo (NAV_INCOMPLETO) são contadas e ignoradas — nunca viram retorno zero.
 * Só para exibição (float); a contabilidade permanece em Decimal no motor. */
export function navSummary(nav: NavRow[]): NavSummary {
  const ok = nav.filter((n) => n.nav_brl != null).map((n) => Number(n.nav_brl));
  if (!ok.length || ok.some((v) => !Number.isFinite(v))) return null;
  const first = ok[0]!,
    last = ok[ok.length - 1]!;
  if (first === 0) return null;
  return { first, last, ret: last / first - 1, incomplete: nav.length - ok.length, sessions: nav.length };
}

/** Índices (únicos, crescentes) de até `max` rótulos do eixo de datas, incluindo primeiro e último ponto. */
export function axisTicks(n: number, max: number): number[] {
  if (n <= 0 || max <= 0) return [];
  if (n === 1 || max === 1) return [0];
  const k = Math.min(max, n);
  return [...new Set(Array.from({ length: k }, (_, i) => Math.round((i * (n - 1)) / (k - 1))))];
}
