// Funções puras (ponto flutuante, só para exibição) do card Retornos.
// Todas rejeitam entradas não finitas devolvendo null; nunca preenchem lacunas.

const DAY_MS = 86_400_000;
const DAYS_PER_YEAR = 365.25;
export const TRADING_DAYS = 252;

/** Anos decorridos entre duas datas ISO (dias corridos / 365,25). */
export function yearsBetween(fromISO: string, toISO: string): number | null {
  const a = Date.parse(fromISO + "T00:00:00Z"),
    b = Date.parse(toISO + "T00:00:00Z");
  if (!Number.isFinite(a) || !Number.isFinite(b) || b <= a) return null;
  return (b - a) / DAY_MS / DAYS_PER_YEAR;
}

/** Retorno acumulado r em `years` anos → taxa anualizada composta (1+r)^(1/anos)-1. */
export function annualize(r: number | null, years: number | null): number | null {
  if (r == null || years == null || !Number.isFinite(r) || !Number.isFinite(years) || years <= 0 || r <= -1) {
    return null;
  }
  const v = Math.pow(1 + r, 1 / years) - 1;
  return Number.isFinite(v) ? v : null;
}

function cleanCloses(closes: readonly number[]): number[] | null {
  if (closes.length < 2 || closes.some((c) => !Number.isFinite(c) || c <= 0)) return null;
  return closes as number[];
}

/** Drawdown máximo (≤ 0) da série de fechamentos: pior queda pico→vale. */
export function maxDrawdown(closes: readonly number[]): number | null {
  const c = cleanCloses(closes);
  if (!c) return null;
  let peak = c[0]!,
    worst = 0;
  for (const x of c) {
    if (x > peak) peak = x;
    worst = Math.min(worst, x / peak - 1);
  }
  return worst;
}

/** Volatilidade anualizada: desvio-padrão amostral (n-1) dos retornos simples diários × √252. */
export function annualizedVol(closes: readonly number[], periodsPerYear = TRADING_DAYS): number | null {
  const c = cleanCloses(closes);
  if (!c || c.length < 3) return null;
  const r: number[] = [];
  for (let i = 1; i < c.length; i++) r.push(c[i]! / c[i - 1]! - 1);
  const mean = r.reduce((a, b) => a + b, 0) / r.length;
  const variance = r.reduce((a, b) => a + (b - mean) ** 2, 0) / (r.length - 1);
  const v = Math.sqrt(variance * periodsPerYear);
  return Number.isFinite(v) ? v : null;
}
