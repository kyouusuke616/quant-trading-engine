"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Chart } from "./Chart";
import { CandleChart } from "./CandleChart";
import { Gauge } from "./Gauge";
import { Card, KV } from "./Card";
import { api, type Ticker } from "@/lib/types";
import { compact, dateFmt, nf, pct, serverText, tone } from "@/lib/format";
import { Segmented } from "./Segmented";
import { annualize, annualizedVol, maxDrawdown, yearsBetween } from "@/lib/returns";
import { TrendIcon } from "./TrendIcon";
import { parseRange, parseRecent, RANGES, setQueryParam, type Range } from "@/lib/urlstate";

const RETURN_KEYS = ["1M", "3M", "YTD", "1Y", "3Y", "5Y"] as const;
const ANNUALIZED_KEYS: readonly string[] = ["1Y", "3Y", "5Y"];
const MONTHS: Record<string, number> = { "1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60 };

export function AssetTab() {
  const t2 = useTranslations("chart"),
    t = useTranslations("asset"),
    locale = useLocale();
  const [q, setQ] = useState(""),
    [status, setStatus] = useState(""),
    [data, setData] = useState<Ticker | null>(null);
  const [range, setRange] = useState<Range>("1Y"),
    [fundTab, setFundTab] = useState(0);
  const [mode, setMode] = useState<"candles" | "line">("candles");
  const [basis, setBasis] = useState<"price" | "total">("price");
  const [kind, setKind] = useState<"cum" | "ann">("cum");
  const [recent, setRecent] = useState<string[]>([]);

  useEffect(() => {
    try {
      setRecent(parseRecent(localStorage.getItem("recent")));
    } catch {
      setRecent([]);
    }
    setRange(parseRange(new URLSearchParams(location.search).get("range")));
  }, []);
  const pickRange = (r: Range) => {
    setRange(r);
    setQueryParam("range", r, "1Y");
  };
  const load = useCallback(
    async (raw: string) => {
      const symbol = raw.trim().toUpperCase().replace(/\.SA$/, "");
      if (!symbol) return;
      setStatus(`${t("searching")} ${symbol}…`);
      setData(null);
      try {
        const d = await api<Ticker>("/api/ticker?symbol=" + encodeURIComponent(symbol));
        setData(d);
        setStatus("");
        history.replaceState(null, "", location.pathname + location.search + "#" + symbol);
        const list = [symbol, ...recent.filter((x) => x !== symbol)].slice(0, 6);
        setRecent(list);
        try {
          localStorage.setItem("recent", JSON.stringify(list));
        } catch {
          /* armazenamento indisponível */
        }
      } catch (e) {
        setStatus(serverText(locale, (e as Error).message));
      }
    },
    [recent, locale, t],
  );
  useEffect(() => {
    if (location.hash.length > 1) void load(location.hash.slice(1));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const view = useMemo(() => {
    if (!data) return [];
    const s = data.series,
      last = new Date(s[s.length - 1]![0]);
    let from: Date | null = null;
    if (range === "YTD") from = new Date(`${last.getFullYear()}-01-01`);
    else if (MONTHS[range]) {
      from = new Date(last);
      from.setMonth(from.getMonth() - MONTHS[range]!);
    }
    return from ? s.filter((p) => new Date(p[0]) >= from!) : s;
  }, [data, range]);
  const candleView = useMemo(() => {
    if (!data || !view.length) return [];
    const from = view[0]![0];
    return data.candles.filter((c) => c[0] >= from);
  }, [data, view]);
  const fmt = useCallback((v: number) => nf(locale, 2).format(v), [locale]);
  const points = useMemo(
    () =>
      view.map(([label, value]) => ({
        label,
        value,
        extra: ` · ${pct(locale, value / view[0]![1] - 1)} ${t("inPeriod")}`,
      })),
    [view, locale, t],
  );
  // Retorno exibido: base (preço/total) × forma (acumulado/anualizado). A anualização usa os
  // anos reais entre a data-base de preço e o último fechamento (1A/3A/5A); demais ficam acumulados.
  const shown = useMemo(() => {
    const out: Record<string, { value: number | null; bench: number | null; delta: number | null }> = {};
    if (!data) return out;
    const adjust = (k: string, v: number | null | undefined) => {
      if (v == null) return null;
      if (kind === "ann" && ANNUALIZED_KEYS.includes(k)) {
        const b = data.returns_base?.[k];
        return annualize(v, b ? yearsBetween(b, data.last_date) : null);
      }
      return v;
    };
    for (const k of RETURN_KEYS) {
      const src = basis === "total" ? data.returns_total?.[k] : data.returns[k];
      const value = adjust(k, src);
      const bench = adjust(k, data.benchmark?.returns[k]);
      const price = adjust(k, data.returns[k]);
      out[k] = { value, bench, delta: price != null && bench != null ? price - bench : null };
    }
    return out;
  }, [data, basis, kind]);
  const maxAbs = useMemo(() => Math.max(0, ...RETURN_KEYS.map((k) => Math.abs(shown[k]?.value ?? 0))), [shown]);
  const risk = useMemo(() => {
    const closes = view.map((p) => p[1]);
    return { dd: maxDrawdown(closes), vol: annualizedVol(closes) };
  }, [view]);
  const totalAvailable = !!data && RETURN_KEYS.some((k) => data.returns_total?.[k] != null);
  const btn = "rounded-lg px-4 py-2 text-sm";

  return (
    <div>
      <form
        className="flex gap-2"
        autoComplete="off"
        onSubmit={(e) => {
          e.preventDefault();
          void load(q);
        }}
      >
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          maxLength={10}
          placeholder={t("placeholder")}
          aria-label={t("search")}
          className="flex-1 rounded-lg border border-ctl bg-card p-3 text-base uppercase text-fg"
        />
        <button className={`${btn} bg-ac font-medium text-bg`}>{t("search")}</button>
      </form>
      <div className="my-2 flex flex-wrap gap-1.5">
        {recent.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => void load(s)}
            className="rounded-lg bg-card px-2.5 py-1 text-mut"
          >
            {s}
          </button>
        ))}
      </div>
      <p role="status" className="text-mut">
        {status}
      </p>
      {data && (
        <>
          <header>
            <h1 className="mt-2 text-[22px]">
              {data.symbol} <small className="text-sm font-normal text-mut">{data.name}</small>
            </h1>
            <div className="text-[34px] font-semibold">
              {fmt(data.price)} <span className="text-sm text-mut">{data.currency}</span>{" "}
              <span className={`ml-2 text-lg ${tone(data.change)}`}>
                {data.change > 0 ? (
                  <TrendIcon dir="up" />
                ) : data.change < 0 ? (
                  <TrendIcon dir="down" />
                ) : (
                  <span aria-hidden="true">■</span>
                )}{" "}
                {data.change > 0 ? "+" : ""}
                {fmt(data.change)} {pct(locale, data.change_pct)}
              </span>
            </div>
            <p className="text-[13px] text-mut">
              {t("lastClose")}: {dateFmt(locale, data.last_date)} · {data.exchange}
            </p>
          </header>
          <Card>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <Segmented
                label={t2("range")}
                value={range}
                onChange={pickRange}
                options={RANGES.map((r) => ({ id: r, text: t(`period.${r}`) }))}
              />
              <Segmented
                label={t2("type")}
                value={mode}
                onChange={setMode}
                options={[
                  { id: "candles", text: t2("candles") },
                  { id: "line", text: t2("line") },
                ]}
              />
            </div>
            {mode === "candles" && candleView.length > 0 ? (
              <CandleChart candles={candleView} format={fmt} />
            ) : (
              <Chart points={points} format={fmt} />
            )}
          </Card>
          <div className="grid gap-3 md:grid-cols-2">
            <Card title={t("returns")}>
              <div className="mb-2 flex flex-wrap gap-2">
                <Segmented
                  label={t("basisLabel")}
                  value={basis}
                  onChange={setBasis}
                  options={[
                    { id: "price", text: t("basisPrice") },
                    { id: "total", text: t("basisTotal") },
                  ]}
                />
                <Segmented
                  label={t("kindLabel")}
                  value={kind}
                  onChange={setKind}
                  options={[
                    { id: "cum", text: t("kindCum") },
                    { id: "ann", text: t("kindAnn") },
                  ]}
                />
              </div>
              <p className="mb-2 text-xs text-mut">
                {t("returnsAsOf", { date: dateFmt(locale, data.last_date) })} ·{" "}
                {t(basis === "total" ? "returnsKindTotal" : "returnsKindPrice")} ·{" "}
                {t(kind === "ann" ? "returnsKindAnn" : "returnsKindCum")}
              </p>
              {basis === "total" && !totalAvailable && <p className="mb-2 text-xs text-mut">{t("totalNA")}</p>}
              <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                {RETURN_KEYS.map((k) => {
                  const { value: v, delta } = shown[k] ?? { value: null, delta: null };
                  const name = t(`period.${k}`);
                  const baseDate = data.returns_base?.[k] ?? null;
                  const width = v == null || maxAbs === 0 ? 0 : Math.max(4, (Math.abs(v) / maxAbs) * 100);
                  return (
                    <li
                      key={k}
                      className="rounded-md bg-tile p-2.5 text-center"
                      aria-label={`${name}: ${v == null ? t("returnsNA") : pct(locale, v)}`}
                      title={
                        v == null
                          ? t("returnsNAWhy")
                          : baseDate
                            ? t("returnsFromTo", {
                                from: dateFmt(locale, baseDate),
                                to: dateFmt(locale, data.last_date),
                              })
                            : undefined
                      }
                    >
                      <b className={`num block ${v == null ? "text-mut" : tone(v)}`}>{pct(locale, v)}</b>
                      <span className="text-xs text-fg/70">{name}</span>
                      <span aria-hidden="true" className="mt-1.5 block h-1 rounded-full bg-line">
                        <span
                          className={`block h-1 rounded-full ${v != null && v < 0 ? "bg-dn" : "bg-up"}`}
                          style={{ width: `${width}%` }}
                        />
                      </span>
                      {data.benchmark && (
                        <span
                          className={`num mt-1 block text-[11px] ${delta == null ? "text-mut" : tone(delta)}`}
                          title={t("vsBenchNote")}
                        >
                          {t("vsBench", { name: data.benchmark.name })}{" "}
                          {delta == null ? "—" : `${delta > 0 ? "+" : ""}${nf(locale, 2).format(delta * 100)} p.p.`}
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
              <h3 className="mb-1 mt-3 text-[13px] font-medium">
                {t("riskTitle", { range: t.has(`period.${range}`) ? t(`period.${range}`) : range })}
              </h3>
              <KV
                rows={[
                  [t("maxDD"), pct(locale, risk.dd), risk.dd != null && risk.dd < 0 ? "text-dn" : ""],
                  [t("volAnn"), risk.vol == null ? "—" : nf(locale, 2).format(risk.vol * 100) + "%"],
                ]}
              />
              <p className="mt-1 text-xs text-mut">{t("riskNote")}</p>
            </Card>
            <Card title={t("signals")}>
              <Gauge signal={data.signal} />
              <p className="text-center text-xl font-semibold">{serverText(locale, data.signal.label)}</p>
              <details className="mt-2 text-[13px]">
                <summary>{t("how")}</summary>
                <ul>
                  {Object.entries(data.signal.votes).map(([k, x]) => (
                    <li key={k}>
                      {serverText(locale, k)}: {x > 0 ? t("bull") : t("bear")}
                    </li>
                  ))}
                  {data.signal.rsi14 != null && <li>RSI14 = {nf(locale, 1).format(data.signal.rsi14)}</li>}
                </ul>
                <p className="text-mut">{t("heur")}</p>
              </details>
            </Card>
          </div>
          <Card title={t("stats")}>
            <KV
              rows={[
                [t("vol"), compact(locale, data.volume)],
                [t("vol30"), compact(locale, data.volume_avg_30d)],
                [t("hi52"), fmt(data.high_52w)],
                [t("lo52"), fmt(data.low_52w)],
              ]}
            />
          </Card>
          <Card title={t("fund")}>
            {data.fundamentals ? (
              <>
                <div className="mb-2 flex gap-1">
                  {data.fundamentals.groups.map((g, i) => (
                    <button
                      key={g.title}
                      type="button"
                      aria-pressed={i === fundTab}
                      onClick={() => setFundTab(i)}
                      className={`rounded-lg px-3 py-1 ${i === fundTab ? "bg-on" : "text-mut"}`}
                    >
                      {g.title}
                    </button>
                  ))}
                </div>
                <KV rows={data.fundamentals.groups[fundTab]?.items ?? []} />
              </>
            ) : (
              <p className="text-[13px] text-mut">{t("noFund")}</p>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
