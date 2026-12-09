"use strict";
// Gráfico de linha em canvas. points: [[rótulo, valor|null]]; null = lacuna (nunca zero).
function lineChart(cv, tip, points, fmt, hover) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = +cv.getAttribute("height");
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.scale(dpr, dpr);
  const ys = points.map((p) => p[1]).filter((v) => v != null);
  if (points.length < 2 || !ys.length) return;
  const lo = Math.min(...ys), hi = Math.max(...ys), pad = 56;
  const X = (i) => i / (points.length - 1) * (W - pad - 4) + 4, Y = (v) => H - 16 - (v - lo) / (hi - lo || 1) * (H - 32);
  const up = ys[ys.length - 1] >= ys[0], col = up ? "#22c08a" : "#f0475a";
  g.strokeStyle = "#222831"; g.fillStyle = "#8b929a"; g.font = "11px system-ui"; g.textAlign = "right";
  for (let k = 0; k < 4; k++) { const v = lo + (hi - lo) * k / 3, y = Y(v);
    g.beginPath(); g.moveTo(0, y); g.lineTo(W - pad, y); g.stroke(); g.fillText(fmt(v), W, y + 4); }
  g.strokeStyle = col; g.lineWidth = 2; g.beginPath(); let pen = false;
  points.forEach((p, i) => { if (p[1] == null) { pen = false; return; }
    pen ? g.lineTo(X(i), Y(p[1])) : g.moveTo(X(i), Y(p[1])); pen = true; });
  g.stroke();
  points.forEach((p, i) => { if (p[1] == null) { g.strokeStyle = "#e0a030"; g.lineWidth = 1;
    g.beginPath(); g.moveTo(X(i), 0); g.lineTo(X(i), H); g.setLineDash([3, 3]); g.stroke(); g.setLineDash([]); } });
  if (hover != null) { const x = X(hover), v = points[hover][1];
    g.strokeStyle = "#8b929a"; g.lineWidth = 1; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke();
    if (v != null) { g.fillStyle = col; g.beginPath(); g.arc(x, Y(v), 4, 0, 7); g.fill(); }
    tip.textContent = points[hover][0] + " · " + (v == null ? "NAV_INCOMPLETO" : fmt(v)) + (points[hover][2] || "");
  } else tip.textContent = t("hover");
}
function hoverable(cv, getPoints, redraw) {
  cv.addEventListener("mousemove", (e) => { const pts = getPoints(), r = cv.getBoundingClientRect();
    const i = Math.round((e.clientX - r.left - 4) / (r.width - 60) * (pts.length - 1));
    redraw(Math.max(0, Math.min(pts.length - 1, i))); });
  cv.addEventListener("mouseleave", () => redraw());
}
