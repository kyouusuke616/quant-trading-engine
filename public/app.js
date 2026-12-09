"use strict";
const $ = (id) => document.getElementById(id);
const loc = () => LANG === "en" ? "en-US" : "pt-BR";
const nf = (d) => new Intl.NumberFormat(loc(), {minimumFractionDigits: d, maximumFractionDigits: d});
const pct = (v) => v == null ? "—" : (v > 0 ? "+" : "") + nf(2).format(v * 100) + "%";
const cls = (v) => v > 0 ? "up" : v < 0 ? "dn" : "";
const compact = (v) => new Intl.NumberFormat(loc(), {notation: "compact", maximumFractionDigits: 2}).format(v);
const RANGES = ["1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "Max"];
let data = null, range = "1Y", view = [];

function el(tag, text, className) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (className) e.className = className;
  return e;
}
async function load(raw) {
  const symbol = raw.trim().toUpperCase().replace(/\.SA$/, "");
  if (!symbol) return;
  $("status").textContent = t("searching") + " " + symbol + "…"; $("panel").hidden = true;
  try {
    const r = await fetch("/api/ticker?symbol=" + encodeURIComponent(symbol)), j = await r.json();
    if (!r.ok) throw new Error(tr(j.error || t("err")));
    data = j; $("status").textContent = ""; history.replaceState(null, "", "#" + symbol); remember(symbol); render();
  } catch (e) { $("status").textContent = e.message; }
}
function remember(s) {
  const list = [s, ...JSON.parse(localStorage.getItem("recent") || "[]").filter((x) => x !== s)].slice(0, 6);
  localStorage.setItem("recent", JSON.stringify(list)); showRecent();
}
function showRecent() {
  const box = $("recent"); box.replaceChildren();
  for (const s of JSON.parse(localStorage.getItem("recent") || "[]")) { const b = el("button", s); b.type = "button"; b.onclick = () => load(s); box.append(b); }
}
function labels() {
  $("q").placeholder = t("search_ph"); $("go").textContent = t("search");
  $("h-ret").textContent = t("returns"); $("h-sig").textContent = t("signals"); $("h-how").textContent = t("how");
  $("heur").textContent = t("heur"); $("h-stats").textContent = t("stats");
}
function render() {
  if (!data) return; const d = data; labels();
  $("sym").textContent = d.symbol; $("name").textContent = d.name;
  $("price").textContent = nf(2).format(d.price); $("cur").textContent = d.currency;
  const c = $("chg"); c.className = cls(d.change);
  c.textContent = (d.change > 0 ? "+" : "") + nf(2).format(d.change) + "  " + pct(d.change_pct);
  $("meta").textContent = t("last_close") + ": " + d.last_date + " · " + (d.exchange || "");
  const rb = $("ranges"); rb.replaceChildren();
  for (const r of RANGES) { const b = el("button", r, r === range ? "on" : ""); b.type = "button"; b.onclick = () => { range = r; render(); }; rb.append(b); }
  const rt = $("returns"); rt.replaceChildren();
  for (const k of ["1M", "3M", "YTD", "1Y", "3Y", "5Y"]) { const v = d.returns[k], x = el("div", null, "tile"); x.append(el("b", pct(v), cls(v)), el("span", k)); rt.append(x); }
  const st = $("stats"); st.replaceChildren();
  for (const [k, v] of [[t("vol"), compact(d.volume)], [t("vol30"), compact(d.volume_avg_30d)], [t("hi52"), nf(2).format(d.high_52w)], [t("lo52"), nf(2).format(d.low_52w)]]) {
    const row = el("div"); row.append(el("span", k), el("b", v)); st.append(row); }
  gauge(d.signal); fundamentals(d.fundamentals);
  $("foot").textContent = tr(d.source) + ". " + tr(d.disclaimer);
  $("panel").hidden = false; draw();
}
function gauge(s) {
  const svg = $("gauge"); svg.replaceChildren();
  const ns = "http://www.w3.org/2000/svg", cx = 100, cy = 100, r = 80, pt = (a, rad) => [cx + rad * Math.cos(a), cy - rad * Math.sin(a)];
  ["#f0475a", "#b0414f", "#8b929a", "#4a7fd0", "#4a8cff"].forEach((col, i) => {
    const a0 = Math.PI - i * Math.PI / 5 - 0.04, a1 = Math.PI - (i + 1) * Math.PI / 5 + 0.04, [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
    const p = document.createElementNS(ns, "path"); p.setAttribute("d", `M${x0},${y0} A${r},${r} 0 0 1 ${x1},${y1}`);
    p.setAttribute("stroke", col); p.setAttribute("stroke-width", 7); p.setAttribute("fill", "none"); svg.append(p); });
  const [nx, ny] = pt(Math.PI / 2 - s.score * Math.PI / 2, 66), n = document.createElementNS(ns, "line");
  for (const [k, v] of [["x1", cx], ["y1", cy], ["x2", nx], ["y2", ny], ["stroke", "#e6e8eb"], ["stroke-width", 3], ["stroke-linecap", "round"]]) n.setAttribute(k, v);
  svg.append(n); $("signal").textContent = tr(s.label);
  const v = $("votes"); v.replaceChildren();
  for (const [k, x] of Object.entries(s.votes)) v.append(el("li", tr(k) + ": " + (x > 0 ? t("up") : t("down"))));
  if (s.rsi14 != null) v.append(el("li", "RSI14 = " + nf(1).format(s.rsi14)));
}
function fundamentals(f) {
  const box = $("fund"); box.replaceChildren(); box.append(el("h2", t("fund")));
  if (!f) { box.append(el("p", t("no_fund"), "muted")); return; }
  const tabs = el("div", null, "tabs"), body = el("div", null, "kv");
  const show = (g, btn) => { for (const b of tabs.children) b.className = b === btn ? "on" : ""; body.replaceChildren();
    for (const [k, v] of g.items) { const row = el("div"); row.append(el("span", k), el("b", v)); body.append(row); } };
  f.groups.forEach((g, i) => { const b = el("button", g.title); b.type = "button"; b.onclick = () => show(g, b); tabs.append(b); if (i === 0) show(g, b); });
  box.append(tabs, body, el("p", f.source + (f.captured_at ? " (" + f.captured_at + ")" : "") + ". " + f.note, "muted"));
}
function slice() {
  const s = data.series, last = new Date(s[s.length - 1][0]);
  const months = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60}[range]; let from = null;
  if (range === "YTD") from = new Date(last.getFullYear() + "-01-01");
  else if (months) { from = new Date(last); from.setMonth(from.getMonth() - months); }
  return from ? s.filter((p) => new Date(p[0]) >= from) : s;
}
function draw(h) {
  if (!data) return; view = slice(); const base = view[0] && view[0][1];
  lineChart($("chart"), $("tip"), view.map((p) => [p[0], p[1], " · " + pct(p[1] / base - 1) + " " + t("in_period")]), (v) => nf(2).format(v), h);
}
hoverable($("chart"), () => view, draw);
addEventListener("resize", () => draw());
$("search").addEventListener("submit", (e) => { e.preventDefault(); load($("q").value); });
