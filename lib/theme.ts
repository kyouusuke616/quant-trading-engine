/** Espelho de brand/tokens.css para canvas/SVG (que não leem variáveis CSS). Manter em sincronia. */
export const Q = {
  line: "#262c34",
  text1: "#e6e9ed",
  text3: "#8b95a1",
  accent: "#5aa9e6",
  pos: "#5cc09a",
  neg: "#e5736b",
  warn: "#d9a441",
} as const;

/** Família real carregada (next/font gera nome com hash): lê do body. */
export const canvasFont = (): string =>
  typeof document === "undefined" ? "sans-serif" : getComputedStyle(document.body).fontFamily || "sans-serif";
