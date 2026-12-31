import { css, pow10 } from "./util.js";

export const STYLE = {
  aghoa2: ["--a1", "solid", 3], lsrtde: ["--a2", "solid", 2], jso: ["--a3", "solid", 2], lshade: ["--a4", "solid", 2],
  ipop: ["--a5", "solid", 2], aghoa2c: ["--a6", "dash", 2], de: ["--g1", "dot", 1.6], abc: ["--g1", "dashdot", 1.6],
  pso: ["--g2", "dash", 1.6], gwo: ["--g2", "dot", 1.6], aghoa1: ["--g1", "longdash", 1.8]
};
export const SYMBOL = { aghoa2: "circle", lsrtde: "square", jso: "diamond", lshade: "triangle-up", ipop: "cross", aghoa2c: "circle-open", de: "x-thin-open", abc: "triangle-down", pso: "star", gwo: "hexagon", aghoa1: "square-open" };
export const NAME = {};
export const color = a => css(STYLE[a][0]);
export const alpha = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${n >> 8 & 255},${n & 255},${a})`; };
const DASH = { solid: "", dash: "7 4", dot: "2 3", dashdot: "6 3 2 3", longdash: "10 4" };
export const legend = algs => `<div class="legend">${algs.map(a => `<span><svg viewBox="0 0 26 8"><line x1="0" x2="26" y1="4" y2="4" stroke="var(${STYLE[a][0]})" stroke-width="${STYLE[a][2] + .6}" stroke-dasharray="${DASH[STYLE[a][1]]}"/></svg>${NAME[a]}</span>`).join("")}</div>`;

export function axis(title, o = {}) {
  const line = css("--line");
  return { title: { text: title, standoff: 10, font: { size: 13 } }, gridcolor: line, zeroline: false, linecolor: css("--muted"), tickcolor: line, automargin: true, tickfont: { size: 12.5 }, ...o };
}
/** Log axis with readable powers of ten. lo, hi are exponents. */
export function logAxis(title, lo, hi, o = {}) {
  lo = Math.floor(lo); hi = Math.ceil(hi);
  if (hi - lo < 1) hi = lo + 1;
  const n = hi - lo, s = n > 14 ? 4 : n > 7 ? 2 : 1, v = [];
  for (let k = lo; k <= hi; k += s) v.push(k);
  return axis(title, { type: "log", range: [lo - .05 * n, hi + .03 * n], tickvals: v.map(k => 10 ** k), ticktext: v.map(k => k === 0 ? "1" : k === 1 ? "10" : pow10(k)), ...o });
}
export function layout(o = {}) {
  return {
    font: { family: "Hanken, Segoe UI, sans-serif", size: 13.5, color: css("--ink") }, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
    margin: { l: 62, r: 16, t: 10, b: 48 }, showlegend: false, hovermode: "closest", bargap: .35,
    hoverlabel: { bgcolor: css("--ink"), bordercolor: css("--ink"), font: { color: css("--panel"), family: "Hanken, sans-serif", size: 13 } }, ...o
  };
}
export function draw(node, data, lay) {
  if (!node?.isConnected) return Promise.resolve();
  return Plotly.react(node, data, layout(lay), { responsive: true, displaylogo: false, displayModeBar: "hover", modeBarButtonsToRemove: ["select2d", "lasso2d", "autoScale2d"], toImageButtonOptions: { format: "svg", filename: node.id || "chart" } });
}
export const FLOOR = 1e-8;
export const up = v => v === null ? null : Math.max(v, FLOOR);

/** Median curve with an interquartile band. q: [q25, q50, q75], x: evaluation fractions. */
export function band(a, x, q, focus = true) {
  const c = color(a), [v, dash, w] = STYLE[a], out = [];
  if (focus) out.push({ x: [...x, ...[...x].reverse()], y: [...q[2].map(up), ...q[0].map(up).reverse()], fill: "toself", fillcolor: alpha(c, .13), line: { width: 0 }, hoverinfo: "skip", type: "scatter", mode: "lines" });
  out.push({ x, y: q[1].map(up), name: NAME[a], type: "scatter", mode: "lines", line: { color: c, width: w, dash }, hovertemplate: `${NAME[a]}<br>%{x:.0%} of the budget<br>error %{y:.3g}<extra></extra>` });
  return out;
}
export function curveLayout(tr, xt = "Share of the evaluation budget") {
  let lo = Infinity, hi = -Infinity;
  for (const t of tr) for (const v of t.y) if (v > 0) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  return { xaxis: axis(xt, { range: [0, 1], tickformat: ".0%" }), yaxis: logAxis("Error", Math.log10(lo), Math.log10(hi)) };
}
/** Runs as a strip with a median tick, per method. rows: [[alg, errors]] */
export function strip(rows) {
  const tr = [], n = rows.length;
  let lo = Infinity, hi = 0;
  rows.forEach(([a, e], i) => {
    const c = color(a), y = n - 1 - i;
    e = e.map(up);
    for (const v of e) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    const s = [...e].sort((p, q) => p - q), m = s.length % 2 ? s[(s.length - 1) / 2] : Math.sqrt(s[s.length / 2 - 1] * s[s.length / 2]);
    tr.push({ x: e, y: e.map((_, k) => y + .27 * Math.sin(k * 2.399)), mode: "markers", type: "scatter", marker: { color: c, size: 7, opacity: .5, symbol: SYMBOL[a] }, hovertemplate: `${NAME[a]}<br>error %{x:.4g}<extra></extra>` });
    tr.push({ x: [m, m], y: [y - .36, y + .36], mode: "lines", type: "scatter", line: { color: css("--ink"), width: 3 }, hovertemplate: `${NAME[a]}<br>median %{x:.4g}<extra></extra>` });
  });
  return [tr, { margin: { l: 104, r: 16, t: 10, b: 48 }, xaxis: logAxis("Final error", Math.log10(lo), Math.log10(hi)), yaxis: axis("", { range: [-.6, n - .4], tickvals: rows.map((_, i) => n - 1 - i), ticktext: rows.map(r => NAME[r[0]]), gridcolor: "rgba(0,0,0,0)" }) }];
}
export const floorNote = "Errors below 10\u207b\u2078 count as solved and are drawn at 10\u207b\u2078.";
