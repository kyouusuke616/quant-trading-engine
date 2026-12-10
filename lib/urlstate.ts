export const TABS = ["asset", "sim"] as const;
export type Tab = (typeof TABS)[number];
export const RANGES = ["1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "Max"] as const;
export type Range = (typeof RANGES)[number];

export const parseTab = (s: string | null | undefined): Tab => (s === "sim" ? "sim" : "asset");
export const parseRange = (s: string | null | undefined): Range =>
  (RANGES as readonly string[]).includes(s ?? "") ? (s as Range) : "1Y";

/** Lista de tickers recentes do localStorage; qualquer dado inválido/corrompido vira lista vazia. */
export function parseRecent(raw: string | null): string[] {
  try {
    const v: unknown = JSON.parse(raw ?? "[]");
    if (!Array.isArray(v)) return [];
    return v.filter((x): x is string => typeof x === "string" && /^[A-Z0-9]{1,10}$/.test(x)).slice(0, 6);
  } catch {
    return [];
  }
}

/** Atualiza um parâmetro da query sem recarregar e preservando o hash (ticker). Valor padrão sai da URL. */
export function setQueryParam(key: string, value: string, def: string): void {
  const p = new URLSearchParams(location.search);
  if (value === def) p.delete(key);
  else p.set(key, value);
  const qs = p.toString();
  history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
}
