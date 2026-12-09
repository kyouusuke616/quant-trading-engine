"use strict";
const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("pt-BR", {minimumFractionDigits: d, maximumFractionDigits: d});
const pct = (v) => v == null ? "—" : (v > 0 ? "+" : "") + nf(2).format(v * 100) + "%";
const cls = (v) => v > 0 ? "up" : v < 0 ? "dn" : "";
const compact = (v) => new Intl.NumberFormat("pt-BR", {notation: "compact", maximumFractionDigits: 2}).format(v);
const RANGES = ["1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "Máx"];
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
  $("status").textContent = "Buscando " + symbol + "…";
  $("panel").hidden = true;
  try {
    const r = await fetch("/api/ticker?symbol=" + encodeURIComponent(symbol));
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || "Erro");
    data = j; $("status").textContent = "";
    location.hash = symbol; remember(symbol); render();
  } catch (e) { $("status").textContent = e.message; }
}

function remember(s) {
  const list = [s, ...JSON.parse(localStorage.getItem("recent") || "[]").filter((x) => x !== s)].slice(0, 6);
  localStorage.setItem("recent", JSON.stringify(list)); showRecent();
}
function showRecent() {
  const box = $("recent"); box.replaceChildren();
  for (const s of JSON.parse(localStorage.getItem("recent") || "[]")) {
    const b = el("button", s); b.type = "button"; b.onclick = () => load(s); box.append(b);
  }
}

function render() {
  const d = data;
  $("sym").textContent = d.symbol; $("name").textContent = d.name;
  $("price").textContent = nf(2).format(d.price); $("cur").textContent = d.currency;
  const c = $("chg"); c.className = cls(d.change);
  c.textContent = (d.change > 0 ? "+" : "") + nf(2).format(d.change) + "  " + pct(d.change_pct);
  $("meta").textContent = "Último fechamento: " + d.last_date + " · " + (d.exchange || "");
  const rb = $("ranges"); rb.replaceChildren();
  for (const r of RANGES) {
    const b = el("button", r, r === range ? "on" : ""); b.type = "button";
    b.onclick = () => { range = r; render(); }; rb.append(b);
  }
  const rt = $("returns"); rt.replaceChildren();
  for (const k of ["1M", "3M", "YTD", "1Y", "3Y", "5Y"]) {
    const v = d.returns[k], t = el("div", null, "tile");
    t.append(el("b", pct(v), cls(v)), el("span", k)); rt.append(t);
  }
  const st = $("stats"); st.replaceChildren();
  for (const [k, v] of [["Volume", compact(d.volume)], ["Volume médio (30D)", compact(d.volume_avg_30d)],
      ["Máx. 52 sem.", nf(2).format(d.high_52w)], ["Mín. 52 sem.", nf(2).format(d.low_52w)]]) {
    const row = el("div"); row.append(el("span", k), el("b", v)); st.append(row);
  }
  gauge(d.signal); fundamentals(d.fundamentals);
  $("foot").textContent = d.source + ". " + d.disclaimer;
  $("panel").hidden = false; draw();
}

function gauge(s) {
  const svg = $("gauge"); svg.replaceChildren();
  const ns = "http://www.w3.org/2000/svg", cx = 100, cy = 100, r = 80;
  const pt = (a, rad) => [cx + rad * Math.cos(a), cy - rad * Math.sin(a)];
  const cols = ["#f0475a", "#b0414f", "#8b929a", "#4a7fd0", "#4a8cff"];
  cols.forEach((col, i) => {
    const a0 = Math.PI - i * Math.PI / 5 - 0.04, a1 = Math.PI - (i + 1) * Math.PI / 5 + 0.04;
    const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
    const p = document.createElementNS(ns, "path");
    p.setAttribute("d", `M${x0},${y0} A${r},${r} 0 0 1 ${x1},${y1}`);
    p.setAttribute("stroke", col); p.setAttribute("stroke-width", 7); p.setAttribute("fill", "none");
    svg.append(p);
  });
  const a = Math.PI / 2 - s.score * Math.PI / 2, [nx, ny] = pt(a, 66);
  const n = document.createElementNS(ns, "line");
  for (const [k, v] of [["x1", cx], ["y1", cy], ["x2", nx], ["y2", ny], ["stroke", "#e6e8eb"], ["stroke-width", 3], ["stroke-linecap", "round"]]) n.setAttribute(k, v);
  svg.append(n);
  $("signal").textContent = s.label;
  const v = $("votes"); v.replaceChildren();
  for (const [k, x] of Object.entries(s.votes)) v.append(el("li", k + ": " + (x > 0 ? "alta" : "baixa")));
  if (s.rsi14 != null) v.append(el("li", "RSI14 = " + nf(1).format(s.rsi14)));
}

function fundamentals(f) {
  const box = $("fund"); box.replaceChildren();
  box.append(el("h2", "Indicadores fundamentalistas"));
  if (!f) {
    box.append(el("p", "Sem indicadores cadastrados para este ticker. A fonte de cotações não fornece fundamentos; adicione um JSON em src/qtre/panel/data/<TICKER>.json.", "muted"));
    return;
  }
  const tabs = el("div", null, "tabs"), body = el("div", null, "kv");
  const show = (g, btn) => {
    for (const b of tabs.children) b.className = b === btn ? "on" : "";
    body.replaceChildren();
    for (const [k, v] of g.items) { const row = el("div"); row.append(el("span", k), el("b", v)); body.append(row); }
  };
  f.groups.forEach((g, i) => {
    const b = el("button", g.title); b.type = "button"; b.onclick = () => show(g, b); tabs.append(b);
    if (i === 0) show(g, b);
  });
  box.append(tabs, body, el("p", f.source + (f.captured_at ? " (" + f.captured_at + ")" : "") + ". " + f.note, "muted"));
}

function slice() {
  const s = data.series, last = new Date(s[s.length - 1][0]);
  const months = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60}[range];
  let from = null;
  if (range === "YTD") from = new Date(last.getFullYear() + "-01-01");
  else if (months) { from = new Date(last); from.setMonth(from.getMonth() - months); }
  return from ? s.filter((p) => new Date(p[0]) >= from) : s;
}

function draw(hover) {
  const cv = $("chart"), dpr = devicePixelRatio || 1;
  const W = cv.clientWidth, H = 260;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.scale(dpr, dpr);
  view = slice(); if (view.length < 2) return;
  const ys = view.map((p) => p[1]), lo = Math.min(...ys), hi = Math.max(...ys), pad = 30;
  const X = (i) => i / (view.length - 1) * (W - pad - 4) + 4, Y = (v) => H - 16 - (v - lo) / (hi - lo || 1) * (H - 32);
  const up = ys[ys.length - 1] >= ys[0], col = up ? "#22c08a" : "#f0475a";
  g.strokeStyle = "#222831"; g.fillStyle = "#8b929a"; g.font = "11px system-ui"; g.textAlign = "right";
  for (let k = 0; k < 4; k++) {
    const v = lo + (hi - lo) * k / 3, y = Y(v);
    g.beginPath(); g.moveTo(0, y); g.lineTo(W - pad, y); g.stroke(); g.fillText(nf(2).format(v), W, y + 4);
  }
  g.beginPath(); view.forEach((p, i) => i ? g.lineTo(X(i), Y(p[1])) : g.moveTo(X(i), Y(p[1])));
  g.strokeStyle = col; g.lineWidth = 2; g.stroke();
  if (hover != null) {
    const i = hover, x = X(i);
    g.strokeStyle = "#8b929a"; g.lineWidth = 1; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke();
    g.fillStyle = col; g.beginPath(); g.arc(x, Y(view[i][1]), 4, 0, 7); g.fill();
    $("tip").textContent = view[i][0] + " · " + nf(2).format(view[i][1]) + " · " + pct(view[i][1] / ys[0] - 1) + " no período";
  } else $("tip").textContent = "Passe o mouse sobre o gráfico";
}

$("chart").addEventListener("mousemove", (e) => {
  const r = e.target.getBoundingClientRect(), W = r.width - 34;
  const i = Math.round((e.clientX - r.left - 4) / W * (view.length - 1));
  draw(Math.max(0, Math.min(view.length - 1, i)));
});
$("chart").addEventListener("mouseleave", () => draw());
addEventListener("resize", () => data && draw());
$("search").addEventListener("submit", (e) => { e.preventDefault(); load($("q").value); });
showRecent();
if (location.hash.length > 1) load(location.hash.slice(1));
