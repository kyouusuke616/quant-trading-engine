"use strict";
let meta = null, sim = null, navPts = [];
const FIELDS = ["half_spread_bps", "slippage_bps", "fees_bps", "max_name_weight", "initial_cash"];
async function initSim() {
  if (meta) return;
  try { meta = await (await fetch("/api/fixtures")).json(); } catch (e) { $("simstatus").textContent = e.message; return; }
  buildForm();
}
function field(name, label, value, type = "number") {
  const l = el("label"); l.append(el("span", label)); const i = el("input"); i.name = name; i.type = type; i.value = value; i.step = "any"; l.append(i); return l;
}
function buildForm() {
  const f = $("simform"); f.replaceChildren();
  const fx = el("select"); fx.name = "fixture"; for (const x of meta.fixtures) fx.append(new Option(x.id, x.id));
  const ct = el("select"); ct.name = "control"; for (const c of meta.controls) ct.append(new Option(t("c_" + c), c));
  const nd = el("select"); nd.name = "n_decisions"; for (const n of [2, 3]) nd.append(new Option(n, n)); nd.value = 3;
  for (const [k, node] of [["fixture", fx], ["control", ct], ["ndec", nd]]) { const l = el("label"); l.append(el("span", t(k)), node); f.append(l); }
  for (const k of FIELDS) f.append(field(k, t(k) + " [" + meta.limits[k].join("–") + "]", meta.defaults[k]));
  const b = el("button", t("run")); f.append(b);
}
function table(box, rows, cols) {
  box.replaceChildren(); if (!rows.length) return;
  const tb = el("table"), tr0 = el("tr"); for (const c of cols) tr0.append(el("th", c)); tb.append(tr0);
  for (const r of rows) { const row = el("tr"); for (const c of cols) row.append(el("td", r[c] == null ? "—" : String(r[c]))); tb.append(row); }
  box.append(tb);
}
async function runSim(e) {
  e.preventDefault(); const fd = new FormData($("simform")), body = {};
  for (const [k, v] of fd.entries()) body[k] = k === "n_decisions" ? +v : v;
  $("simstatus").textContent = t("running"); $("simout").hidden = true;
  try {
    const r = await fetch("/api/simulate", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}), j = await r.json();
    if (!r.ok) throw new Error(j.error || t("err"));
    sim = j; $("simstatus").textContent = ""; renderSim();
  } catch (x) { $("simstatus").textContent = x.message; }
}
function renderSim() {
  const s = sim, m = s.manifest; $("simout").hidden = false;
  for (const [id, k] of [["h-nav", "nav_title"], ["h-int", "integrity"], ["h-sig2", "signals_t"], ["h-ord", "orders_t"], ["h-fill", "fills_t"], ["h-led", "ledger_t"]]) $(id).textContent = t(k);
  const first = s.nav.find((n) => n.nav_brl != null);
  navPts = s.nav.map((n) => [n.session, n.nav_brl == null ? null : +n.nav_brl, n.nav_brl == null ? "" : " · " + pct(+n.nav_brl / +first.nav_brl - 1)]);
  drawNav();
  const box = $("integrity"); box.replaceChildren();
  const row = (k, v, c) => { const d = el("div"); d.append(el("span", k), el("b", v, c)); box.append(d); };
  row("Replay", s.replay.verified ? "✓ " + t("replay_ok") : "✗ " + t("replay_bad") + (s.replay.error ? ": " + s.replay.error : ""), s.replay.verified ? "up" : "dn");
  row("NAV_INCOMPLETO", s.nav_incomplete + " " + t("incomplete"), s.nav_incomplete ? "warn" : "");
  row(t("snap_hash"), m.snapshot_hash.slice(0, 16) + "…"); row(t("run_id"), m.run_id.slice(0, 16) + "…");
  row(t("code_hash"), String(m.code_hash).slice(0, 16) + "…"); row(t("seeds"), t("deterministic"));
  row("Python", m.python_version); row("Model", m.model_id);
  table($("t-signals"), s.signals.map((x) => ({...x, score: (+x.score).toFixed(4)})), ["instrument_id", "decision_at", "score", "eligible", "reason"]);
  table($("t-orders"), s.orders, ["order_id", "side", "quantity", "target_weight", "created_at", "earliest_execution_at", "reference_price"]);
  table($("t-fills"), s.fills, ["fill_id", "executed_at", "quantity", "price", "spread_cost", "slippage_cost", "fees", "cash_debit"]);
  table($("t-ledger"), s.ledger, ["session", "kind", "instrument_id", "quantity", "cash_delta", "cash_brl"]);
}
function drawNav(h) { lineChart($("navchart"), $("navtip"), navPts, (v) => nf(2).format(v), h); }
hoverable($("navchart"), () => navPts, drawNav);
addEventListener("resize", () => sim && drawNav());
$("simform").addEventListener("submit", runSim);
