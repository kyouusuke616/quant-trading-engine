"use client";
import { useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Chart } from "./Chart";
import { Card, KV } from "./Card";
import { api, type Control, type FixturesMeta, type Row, type SimResult } from "@/lib/types";
import { nf, pct, tone } from "@/lib/format";
import { navSummary } from "@/lib/chart";
import { checkField } from "@/lib/validate";
import { CopyValue } from "./CopyValue";
import { TrendIcon } from "./TrendIcon";

const GROUPS = [
  { id: "costs", fields: ["half_spread_bps", "slippage_bps", "fees_bps"] },
  { id: "portfolio", fields: ["max_name_weight", "initial_cash"] },
] as const;
const FIELDS = GROUPS.flatMap((g) => g.fields);

function Fold({ title, count, children }: { title: string; count: number; children: React.ReactNode }) {
  return (
    <Card>
      <details>
        <summary className="cursor-pointer text-[15px] font-semibold">
          {title} <span className="text-sm font-normal text-mut">({count})</span>
        </summary>
        <div className="mt-2.5">{children}</div>
      </details>
    </Card>
  );
}

function Table({ rows, cols }: { rows: Row[]; cols: string[] }) {
  if (!rows.length) return null;
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-xs">
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c} className="whitespace-nowrap border-b border-line px-2 py-1 text-left font-medium text-mut">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c} className="whitespace-nowrap border-b border-line px-2 py-1">
                  {r[c] == null ? "—" : String(r[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SimTab({ active = true }: { active?: boolean }) {
  const t = useTranslations("sim"),
    locale = useLocale();
  const [meta, setMeta] = useState<FixturesMeta | null>(null),
    [err, setErr] = useState(""),
    [busy, setBusy] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({}),
    [fixture, setFixture] = useState(""),
    [control, setControl] = useState<Control>("strategy");
  const [nDec, setNDec] = useState(3),
    [res, setRes] = useState<SimResult | null>(null);
  const [cmpCtl, setCmpCtl] = useState<"none" | Control>("none"),
    [cmp, setCmp] = useState<SimResult | null>(null),
    [touched, setTouched] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!active || meta) return;
    api<FixturesMeta>("/api/fixtures")
      .then((m) => {
        setMeta(m);
        setForm(m.defaults);
        setFixture(m.fixtures[0]?.id ?? "");
      })
      .catch((e: Error) => setErr(e.message));
  }, [active, meta]);
  const errors = useMemo(
    () => Object.fromEntries(FIELDS.map((k) => [k, checkField(form[k], meta?.limits[k])])),
    [form, meta],
  );
  const invalid = FIELDS.some((k) => errors[k] != null);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setTouched(Object.fromEntries(FIELDS.map((k) => [k, true])));
    if (invalid) return;
    setBusy(true);
    setErr("");
    setRes(null);
    setCmp(null);
    const req = (c: Control) => api<SimResult>("/api/simulate", { fixture, control: c, n_decisions: nDec, ...form });
    try {
      const [a, b] = await Promise.all([
        req(control),
        cmpCtl !== "none" && cmpCtl !== control ? req(cmpCtl) : Promise.resolve(null),
      ]);
      setRes(a);
      setCmp(b);
    } catch (x) {
      setErr((x as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const points = useMemo(() => {
    if (!res) return [];
    const first = Number(res.nav.find((n) => n.nav_brl != null)?.nav_brl);
    return res.nav.map((n) => ({
      label: n.session,
      value: n.nav_brl == null ? null : Number(n.nav_brl),
      extra: n.nav_brl == null ? "" : ` · ${pct(locale, Number(n.nav_brl) / first - 1)}`,
    }));
  }, [res, locale]);
  const compare = useMemo(() => {
    if (!res || !cmp) return undefined;
    const by = new Map(cmp.nav.map((n) => [n.session, n.nav_brl == null ? null : Number(n.nav_brl)]));
    return { name: t(cmp.control), values: res.nav.map((n) => by.get(n.session) ?? null) };
  }, [res, cmp, t]);
  const sum = useMemo(() => (res ? navSummary(res.nav) : null), [res]);
  const fmt = useMemo(() => (v: number) => nf(locale, 2).format(v), [locale]);
  const input = "rounded-md border border-ctl bg-bg p-2 text-sm text-fg";
  const label = "flex flex-col gap-1 text-[13px] text-mut";

  return (
    <div>
      <Card title={t("title")}>
        <form onSubmit={run} noValidate className="flex flex-col gap-4">
          <fieldset className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-2.5">
            <legend className="mb-2 text-sm font-semibold">{t("g_run")}</legend>
            <label className={label}>
              {t("fixture")}
              <select className={input} value={fixture} onChange={(e) => setFixture(e.target.value)}>
                {meta?.fixtures.map((f) => (
                  <option key={f.id}>{f.id}</option>
                ))}
              </select>
            </label>
            <label className={label}>
              {t("control")}
              <select className={input} value={control} onChange={(e) => setControl(e.target.value as Control)}>
                {(meta?.controls ?? []).map((c) => (
                  <option key={c} value={c}>
                    {t(c)}
                  </option>
                ))}
              </select>
            </label>
            <label className={label}>
              {t("compare")}
              <select className={input} value={cmpCtl} onChange={(e) => setCmpCtl(e.target.value as "none" | Control)}>
                <option value="none">{t("noCompare")}</option>
                {(meta?.controls ?? [])
                  .filter((c) => c !== control)
                  .map((c) => (
                    <option key={c} value={c}>
                      {t(c)}
                    </option>
                  ))}
              </select>
            </label>
            <label className={label}>
              {t("n_decisions")}
              <select className={input} value={nDec} onChange={(e) => setNDec(Number(e.target.value))}>
                {[2, 3].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
          </fieldset>
          {meta &&
            GROUPS.map((g) => (
              <fieldset key={g.id} className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-2.5">
                <legend className="mb-2 text-sm font-semibold">{t("g_" + g.id)}</legend>
                {g.fields.map((k) => {
                  const e = touched[k] ? errors[k] : null,
                    hid = `sim-${k}-hint`;
                  return (
                    <label key={k} className={label}>
                      {t(k)} <span className="text-xs">[{meta.limits[k]?.join("–")}]</span>
                      <input
                        className={`${input} ${e ? "border-dn" : ""}`}
                        type="text"
                        inputMode="decimal"
                        value={form[k] ?? ""}
                        aria-invalid={e ? true : undefined}
                        aria-describedby={hid}
                        onBlur={() => setTouched((x) => ({ ...x, [k]: true }))}
                        onChange={(ev) => setForm({ ...form, [k]: ev.target.value })}
                      />
                      <span id={hid} className={`text-xs ${e ? "text-dn" : ""}`}>
                        {e
                          ? t("err_" + e, { min: meta.limits[k]?.[0] ?? "", max: meta.limits[k]?.[1] ?? "" })
                          : t("hint_" + k)}
                      </span>
                    </label>
                  );
                })}
              </fieldset>
            ))}
          <div className="flex flex-wrap items-center gap-3">
            <button
              disabled={busy || !meta || invalid}
              className="rounded-lg bg-ac px-4 py-2 text-sm font-medium text-bg disabled:opacity-50"
            >
              {busy ? t("running") : t("run")}
            </button>
            <span role="status" className="text-[13px] text-mut">
              {!active || !meta ? (err ? "" : t("loading")) : invalid ? t("fixErrors") : ""}
            </span>
          </div>
        </form>
        <p role="status" className="text-dn">
          {err}
        </p>
      </Card>
      {res && (
        <>
          <Card title={t("summary")}>
            <div className="grid grid-cols-2 gap-2 md:grid-cols-4" data-testid="sim-summary">
              <div className="rounded-md bg-tile p-2.5 text-center">
                <b className="block">{sum ? nf(locale, 2).format(sum.last) : "—"}</b>
                <span className="text-xs text-mut">{t("finalNav")}</span>
              </div>
              <div className="rounded-md bg-tile p-2.5 text-center">
                <b className={`block ${sum ? tone(sum.ret) : ""}`}>
                  {sum ? (
                    <>
                      {sum.ret > 0 ? <TrendIcon dir="up" /> : sum.ret < 0 ? <TrendIcon dir="down" /> : null}
                      {sum.ret !== 0 ? " " : ""}
                      {pct(locale, sum.ret)}
                    </>
                  ) : (
                    "—"
                  )}
                </b>
                <span className="text-xs text-mut">{t("periodReturn")}</span>
              </div>
              <div className="rounded-md bg-tile p-2.5 text-center">
                <b className={`block ${res.replay.verified ? "text-up" : "text-dn"}`}>
                  {res.replay.verified ? `✓ ${t("ok")}` : `✗ ${t("fail")}`}
                </b>
                <span className="text-xs text-mut">Replay</span>
              </div>
              <div className="rounded-md bg-tile p-2.5 text-center">
                <b className={`block ${res.nav_incomplete ? "text-warn" : ""}`}>
                  {res.nav_incomplete}/{res.nav.length}
                </b>
                <span className="text-xs text-mut">NAV_INCOMPLETO</span>
              </div>
            </div>
            <p className="mt-2 text-[13px] text-mut">{t("summaryNote")}</p>
          </Card>
          <Card title={t("nav")}>
            <Chart points={points} format={fmt} height={240} name={t(res.control)} compare={compare} />
          </Card>
          <Card title={t("integrity")}>
            <KV
              rows={[
                [
                  "Replay",
                  res.replay.verified
                    ? `✓ ${t("replayOk")}`
                    : `✗ ${t("replayBad")}${res.replay.error ? ": " + res.replay.error : ""}`,
                  res.replay.verified ? "text-up" : "text-dn",
                ],
                ["NAV_INCOMPLETO", `${res.nav_incomplete} ${t("incomplete")}`, res.nav_incomplete ? "text-warn" : ""],
                [t("snapHash"), <CopyValue key="s" value={res.manifest.snapshot_hash} />],
                [t("runId"), <CopyValue key="r" value={res.manifest.run_id} />],
                [t("codeHash"), <CopyValue key="c" value={String(res.manifest.code_hash)} />],
                [t("seeds"), t("deterministic")],
                ["Python", res.manifest.python_version],
                ["Model", res.manifest.model_id],
              ]}
            />
          </Card>
          <Fold title={t("signalsT")} count={res.signals.length}>
            <Table
              cols={["instrument_id", "decision_at", "score", "eligible", "reason"]}
              rows={res.signals.map((s) => ({ ...s, score: Number(s.score).toFixed(4) }))}
            />
          </Fold>
          <Fold title={t("ordersT")} count={res.orders.length}>
            <Table
              rows={res.orders}
              cols={[
                "order_id",
                "side",
                "quantity",
                "target_weight",
                "created_at",
                "earliest_execution_at",
                "reference_price",
              ]}
            />
          </Fold>
          <Fold title={t("fillsT")} count={res.fills.length}>
            <Table
              rows={res.fills}
              cols={[
                "fill_id",
                "executed_at",
                "quantity",
                "price",
                "spread_cost",
                "slippage_cost",
                "fees",
                "cash_debit",
              ]}
            />
          </Fold>
          <Fold title={t("ledgerT")} count={res.ledger.length}>
            <Table
              rows={res.ledger}
              cols={["session", "kind", "instrument_id", "quantity", "cash_delta", "cash_brl"]}
            />
          </Fold>
        </>
      )}
    </div>
  );
}
