// Contrato da API (src/qtre/panel/api.py). `null` em NAV significa NAV_INCOMPLETO, nunca zero.
export type Signal = { score: number; label: string; votes: Record<string, 1 | -1>; rsi14: number | null };
export type Fundamentals = {
  source: string;
  captured_at: string | null;
  note: string;
  groups: { title: string; items: [string, string][] }[];
};
export type Ticker = {
  symbol: string;
  name: string;
  exchange: string | null;
  currency: string;
  last_date: string;
  price: number;
  change: number;
  change_pct: number;
  volume: number;
  volume_avg_30d: number;
  high_52w: number;
  low_52w: number;
  returns: Record<string, number | null>;
  returns_base?: Record<string, string | null>;
  returns_total?: Record<string, number | null>;
  benchmark?: { symbol: string; name: string; basis: "price"; returns: Record<string, number | null> } | null;
  signal: Signal;
  series: [string, number][];
  candles: [string, number, number, number, number, number][];
  fundamentals: Fundamentals | null;
  source: string;
  disclaimer: string;
};
export type FixturesMeta = {
  fixtures: { id: string; snapshot_hash: string; decisions: string[] }[];
  controls: Control[];
  limits: Record<string, [string, string]>;
  defaults: Record<string, string>;
};
export type Control = "strategy" | "cash" | "equal_weight";
export type NavRow = {
  session: string;
  status: string;
  cash_brl: string | null;
  positions_value_brl: string | null;
  nav_brl: string | null;
  receivable_brl: string | null;
  missing_marks: string[];
};
export type Row = Record<string, string | number | boolean | null>;
export type SimResult = {
  manifest: { run_id: string; snapshot_hash: string; code_hash: string; model_id: string; python_version: string };
  control: Control;
  seeds: null;
  nav: NavRow[];
  nav_incomplete: number;
  signals: { instrument_id: string; decision_at: string; score: string; eligible: boolean; reason: string }[];
  orders: Row[];
  fills: Row[];
  ledger: Row[];
  replay: { verified: boolean; error: string | null };
};
export type SimRequest = { fixture: string; control: Control; n_decisions: number } & Record<string, string | number>;

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(
    path,
    body === undefined
      ? undefined
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
  );
  const json = await res.json();
  if (!res.ok) throw new Error(json.error ?? "error");
  return json as T;
}
