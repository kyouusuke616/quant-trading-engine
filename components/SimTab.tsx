"use client";
import { useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Chart } from "./Chart";
import { Card, KV } from "./Card";
import { api, type Control, type FixturesMeta, type Row, type SimResult } from "@/lib/types";
import { nf, pct, tone } from "@/lib/format";
import { navSummary } from "@/lib/chart";

const FIELDS = ["half_spread_bps", "slippage_bps", "fees_bps", "max_name_weight", "initial_cash"] as const;

function Fold({ title, count, children }: { title: string; count: number; children: React.ReactNode }) {
  return <Card><details><summary className="cursor-pointer text-[15px] font-semibold">{title} <span className="text-sm font-normal text-mut">({count})</span></summary>
    <div className="mt-2.5">{children}</div></details></Card>;
}

function Table({ rows, cols }: { rows: Row[]; cols: string[] }) {
  if (!rows.length) return null;
  return (
    <div className="overflow-x-auto"><table className="w-full border-collapse text-xs">
      <thead><tr>{cols.map((c) => <th key={c} className="whitespace-nowrap border-b border-line px-2 py-1 text-left font-medium text-mut">{c}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c} className="whitespace-nowrap border-b border-line px-2 py-1">{r[c] == null ? "—" : String(r[c])}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

export function SimTab() {
  const t = useTranslations("sim"), locale = useLocale();
  const [meta, setMeta] = useState<FixturesMeta | null>(null), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({}), [fixture, setFixture] = useState(""), [control, setControl] = useState<Control>("strategy");
  const [nDec, setNDec] = useState(3), [res, setRes] = useState<SimResult | null>(null);

  useEffect(() => { api<FixturesMeta>("/api/fixtures").then((m) => { setMeta(m); setForm(m.defaults); setFixture(m.fixtures[0]?.id ?? ""); })
    .catch((e: Error) => setErr(e.message)); }, []);

  async function run(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr(""); setRes(null);
    try { setRes(await api<SimResult>("/api/simulate", { fixture, control, n_decisions: nDec, ...form })); }
    catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  const points = useMemo(() => {
    if (!res) return [];
    const first = Number(res.nav.find((n) => n.nav_brl != null)?.nav_brl);
    return res.nav.map((n) => ({ label: n.session, value: n.nav_brl == null ? null : Number(n.nav_brl),
      extra: n.nav_brl == null ? "" : ` · ${pct(locale, Number(n.nav_brl) / first - 1)}` }));
  }, [res, locale]);
  const sum = useMemo(() => (res ? navSummary(res.nav) : null), [res]);
  const fmt = useMemo(() => (v: number) => nf(locale, 2).format(v), [locale]);
  const input = "rounded-md border border-[#2a3038] bg-[#0f1216] p-2 text-sm text-fg";
  const label = "flex flex-col gap-1 text-[13px] text-mut";

  return (
    <div>
      <Card title={t("title")}>
        <form onSubmit={run} className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] items-end gap-2.5">
          <label className={label}>{t("fixture")}<select className={input} value={fixture} onChange={(e) => setFixture(e.target.value)}>
            {meta?.fixtures.map((f) => <option key={f.id}>{f.id}</option>)}</select></label>
          <label className={label}>{t("control")}<select className={input} value={control} onChange={(e) => setControl(e.target.value as Control)}>
            {(meta?.controls ?? []).map((c) => <option key={c} value={c}>{t(c)}</option>)}</select></label>
          <label className={label}>{t("n_decisions")}<select className={input} value={nDec} onChange={(e) => setNDec(Number(e.target.value))}>
            {[2, 3].map((n) => <option key={n}>{n}</option>)}</select></label>
          {meta && FIELDS.map((k) => (
            <label key={k} className={label}>{t(k)} [{meta.limits[k]?.join("–")}]
              <input className={input} type="number" step="any" value={form[k] ?? ""} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></label>))}
          <button disabled={busy || !meta} className="rounded-lg bg-ac px-4 py-2 text-sm text-white disabled:opacity-50">{busy ? t("running") : t("run")}</button>
        </form>
        <p role="status" className="text-dn">{err}</p>
      </Card>
      {res && (<>
        <Card title={t("summary")}>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4" data-testid="sim-summary">
            <div className="rounded-md bg-tile p-2.5 text-center"><b className="block">{sum ? nf(locale, 2).format(sum.last) : "—"}</b><span className="text-xs text-mut">{t("finalNav")}</span></div>
            <div className="rounded-md bg-tile p-2.5 text-center"><b className={`block ${sum ? tone(sum.ret) : ""}`}>{sum ? <><span aria-hidden="true">{sum.ret > 0 ? "▲ " : sum.ret < 0 ? "▼ " : ""}</span>{pct(locale, sum.ret)}</> : "—"}</b><span className="text-xs text-mut">{t("periodReturn")}</span></div>
            <div className="rounded-md bg-tile p-2.5 text-center"><b className={`block ${res.replay.verified ? "text-up" : "text-dn"}`}>{res.replay.verified ? `✓ ${t("ok")}` : `✗ ${t("fail")}`}</b><span className="text-xs text-mut">Replay</span></div>
            <div className="rounded-md bg-tile p-2.5 text-center"><b className={`block ${res.nav_incomplete ? "text-[#e0b94a]" : ""}`}>{res.nav_incomplete}/{res.nav.length}</b><span className="text-xs text-mut">NAV_INCOMPLETO</span></div>
          </div>
          <p className="mt-2 text-[13px] text-mut">{t("summaryNote")}</p>
        </Card>
        <Card title={t("nav")}><Chart points={points} format={fmt} height={240} /></Card>
        <Card title={t("integrity")}><KV rows={[
          ["Replay", res.replay.verified ? `✓ ${t("replayOk")}` : `✗ ${t("replayBad")}${res.replay.error ? ": " + res.replay.error : ""}`, res.replay.verified ? "text-up" : "text-dn"],
          ["NAV_INCOMPLETO", `${res.nav_incomplete} ${t("incomplete")}`, res.nav_incomplete ? "text-[#e0b94a]" : ""],
          [t("snapHash"), res.manifest.snapshot_hash.slice(0, 16) + "…"], [t("runId"), res.manifest.run_id.slice(0, 16) + "…"],
          [t("codeHash"), String(res.manifest.code_hash).slice(0, 16) + "…"], [t("seeds"), t("deterministic")],
          ["Python", res.manifest.python_version], ["Model", res.manifest.model_id]]} /></Card>
        <Fold title={t("signalsT")} count={res.signals.length}><Table cols={["instrument_id", "decision_at", "score", "eligible", "reason"]}
          rows={res.signals.map((s) => ({ ...s, score: Number(s.score).toFixed(4) }))} /></Fold>
        <Fold title={t("ordersT")} count={res.orders.length}><Table rows={res.orders} cols={["order_id", "side", "quantity", "target_weight", "created_at", "earliest_execution_at", "reference_price"]} /></Fold>
        <Fold title={t("fillsT")} count={res.fills.length}><Table rows={res.fills} cols={["fill_id", "executed_at", "quantity", "price", "spread_cost", "slippage_cost", "fees", "cash_debit"]} /></Fold>
        <Fold title={t("ledgerT")} count={res.ledger.length}><Table rows={res.ledger} cols={["session", "kind", "instrument_id", "quantity", "cash_delta", "cash_brl"]} /></Fold>
      </>)}
    </div>
  );
}
