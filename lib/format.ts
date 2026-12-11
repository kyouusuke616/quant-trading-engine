export const nf = (locale: string, d: number) =>
  new Intl.NumberFormat(locale === "en" ? "en-US" : "pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
export const compact = (locale: string, v: number) =>
  new Intl.NumberFormat(locale === "en" ? "en-US" : "pt-BR", { notation: "compact", maximumFractionDigits: 2 }).format(
    v,
  );
export const pct = (locale: string, v: number | null) =>
  v == null ? "—" : (v > 0 ? "+" : "") + nf(locale, 2).format(v * 100) + "%";
export const tone = (v: number) => (v > 0 ? "text-up" : v < 0 ? "text-dn" : "");
/** Texto vindo do servidor em português → inglês quando necessário. */
const EN: [string, string][] = [
  ["Viés de alta", "Bullish bias"],
  ["Viés de baixa", "Bearish bias"],
  ["Neutro", "Neutral"],
  ["Preço vs", "Price vs"],
  ["Ticker inválido: use 4 a 6 letras/números, ex.: BPAC11.", "Invalid ticker: use 4–6 letters/digits, e.g. BPAC11."],
  ["Fonte de cotações indisponível.", "Quote source unavailable."],
  ["Histórico insuficiente para este ticker.", "Not enough history for this ticker."],
  ["Ticker não encontrado ou sem histórico.", "Ticker not found or no history."],
  [
    "Informativo. Não alimenta o motor nem valida desempenho na B3.",
    "Informational. Does not feed the engine or validate B3 performance.",
  ],
  [
    "Yahoo Finance (não oficial); fechamentos diários, sem ajuste de proventos",
    "Yahoo Finance (unofficial); daily closes, not adjusted for dividends",
  ],
];
export function serverText(locale: string, s: string): string {
  if (locale !== "en") return s;
  for (const [pt, en] of EN) if (s.startsWith(pt)) return en + s.slice(pt.length);
  return s;
}
/** Data ISO (aaaa-mm-dd) → formato do idioma (pt: dd/mm/aaaa). Entrada inválida volta intacta. */
export const dateFmt = (locale: string, iso: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m) return iso;
  return new Intl.DateTimeFormat(locale === "en" ? "en-US" : "pt-BR", { timeZone: "UTC" }).format(
    new Date(Date.UTC(+m[1]!, +m[2]! - 1, +m[3]!)),
  );
};
