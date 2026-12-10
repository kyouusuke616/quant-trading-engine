export type FieldError = "empty" | "nan" | "range" | null;

/** Validação de entrada numérica contra [mín, máx] vindos do servidor. Rejeita vazio, texto e não finitos
 * (inclui "1e999"). O servidor continua sendo a validação autoritativa; o valor enviado permanece string. */
export function checkField(v: string | undefined, limits: [string, string] | undefined): FieldError {
  const s = (v ?? "").trim();
  if (!s) return "empty";
  const x = Number(s);
  if (!Number.isFinite(x)) return "nan";
  if (limits) {
    const lo = Number(limits[0]),
      hi = Number(limits[1]);
    if ((Number.isFinite(lo) && x < lo) || (Number.isFinite(hi) && x > hi)) return "range";
  }
  return null;
}
