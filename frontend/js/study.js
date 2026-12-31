import { $, $$, api, clock, css, el, esc, fmt, int, job, median, meta, pct, pval, seg, toast } from "./util.js";
import { FLOOR, NAME, STYLE, SYMBOL, alpha, axis, band, color, curveLayout, draw, floorNote, layout, legend, logAxis, strip } from "./charts.js";

const TABS = [["overview", "Overview"], ["functions", "Function by function"], ["handover", "Hand-over"], ["tables", "Tables"], ["replicate", "Replicate"]];
let S = null, cache = {}, d = 10, tab = "overview", corr = "raw", fid = 10, R = null, live = null;
let rep = { algs: ["aghoa2", "lsrtde"], functions: [1, 5, 10, 13, 20, 26], runs: 5, engine: "python" };
const CPP = { 10: { aghoa2: .123, aghoa2c: .109, lsrtde: .093, jso: .093, lshade: .087, ipop: .126, de: .079, abc: .076, pso: .069, gwo: .09, aghoa1: .114 }, 30: { aghoa2: 1.18, aghoa2c: 1.1, lsrtde: .71, jso: .76, lshade: .75, ipop: 1.72, de: .64, abc: 1.08, pso: .65, gwo: 1.59, aghoa1: 1.84 }, 50: { aghoa2: 2.9, aghoa2c: 3.9, lsrtde: 2.3, jso: 2.2, lshade: 2.1, ipop: 7.8 } };

export async function enter(root, rest) {
  S ??= await api("study");
  if (TABS.some(t => t[0] === rest[0])) tab = rest[0];
  root.append(el(`<div class="page"><header><h1>The CEC 2017 study</h1><p class="muted">29 functions, 10,000·d evaluations per run, 51 runs at d = 10 and 30 and 25 runs at d = 50. All charts are drawn from the stored runs behind the paper.</p></header>
  <div class="sticky"><div id="dim"></div><div class="tabs" role="tablist" style="flex:1">${TABS.map(([k, l]) => `<button role="tab" data-k="${k}">${l}</button>`).join("")}</div></div><div id="body" style="display:grid;gap:22px;grid-template-columns:minmax(0,1fr)"></div></div>`));
  const q = s => $(s, root), body = q("#body"), N = f => meta.catalogue.find(s => s.suite === 17).functions.find(x => x.id === f).name;
  const detail = async () => (cache[d] ??= await api("study/" + d));
  seg(q("#dim"), [[10, "d = 10"], [30, "d = 30"], [50, "d = 50"]], d, v => { d = +v; paint(); });
  q(".tabs").onclick = e => { const b = e.target.closest("button"); if (b) location.hash = "study/" + b.dataset.k; };

  let turn = 0;
  async function paint() {
    const me = ++turn; $$(".tabs button", root).forEach(b => b.setAttribute("aria-selected", b.dataset.k === tab));
    try { const D = await detail(); if (me !== turn || !body.isConnected) return; body.replaceChildren(); await VIEW[tab](D); } catch (e) { toast(e.message); }
  }
  const add = h => { const n = el(h); body.append(n); return n; };
  const mark = (c, i, k = corr) => (k === "raw" ? c.p : c.q)[i] < .05 ? c.dir[i] : 0;

  const VIEW = {
    overview(D) {
      const M = S.dims[d], al = [...M.algs].sort((a, b) => M.rank_mean[a] - M.rank_mean[b]), rivals = D.algs.slice(1), lead = al[0];
      const c = k => M.compare[k][corr], vs = c("lsrtde");
      add(`<section class="sheet"><div class="top"><div style="display:grid;gap:6px"><h2>${lead === "aghoa2" ? "AGHOA-II has the best average rank" : `${NAME[lead]} has the best average rank, AGHOA-II is ${al.indexOf("aghoa2") === 1 ? "second" : "number " + (al.indexOf("aghoa2") + 1)}`} at d = ${d}</h2>
        <p>Its closest relative is L-SRTDE, which is its hunter phase alone. Against it AGHOA-II is better on <b>${vs[0]}</b>, tied on <b>${vs[1]}</b> and worse on <b>${vs[2]}</b> of 29 functions ${corr === "raw" ? "before" : "after"} Holm’s correction.</p></div><div id="corr"></div></div>
        <div class="two"><div><h3>Average rank by mean error, lower is better</h3><div class="chart" id="rank"></div></div><div><h3>Functions where AGHOA-II is better, tied or worse</h3><div class="chart" id="wtl"></div></div></div></section>`);
      add(`<section class="sheet"><div class="top"><h2>Test results per function</h2><div class="legend"><span><i style="--c:var(--good)"></i>AGHOA-II better</span><span><i style="--c:var(--tie)"></i>no difference shown</span><span><i style="--c:var(--bad)"></i>AGHOA-II worse</span></div></div><div class="wide"><div class="chart" id="heat"></div></div><p>Two-sided Mann–Whitney tests at 5 %. Select a cell to open that function.</p></section>`);
      add(`<section class="sheet"><div class="top"><h2>Targets reached over time</h2>${legend(D.algs)}</div><div class="chart l" id="ecdf"></div><p>Share of all pairs of run and error target that are reached, over all functions. The targets run from 10² down to 10⁻⁸ in 51 steps.</p></section>`);
      seg(q("#corr"), [["raw", "Uncorrected"], ["holm", "Holm-corrected"]], corr, v => { corr = v; paint(); });
      const ry = al.map((_, i) => al.length - 1 - i);
      draw(q("#rank"), [{ x: al.map(a => M.rank_mean[a]), y: ry, mode: "markers+text", type: "scatter", text: al.map(a => M.rank_mean[a].toFixed(2)), textposition: "middle right", textfont: { size: 13, color: css("--ink") }, marker: { size: 14, color: al.map(color), symbol: al.map(a => SYMBOL[a]), line: { width: 2, color: al.map(color) } }, hovertemplate: al.map(a => `${NAME[a]}<br>average rank ${M.rank_mean[a].toFixed(2)}<extra></extra>`) }],
        { margin: { l: 104, r: 20, t: 6, b: 46 }, xaxis: axis("Average rank", { range: [1.5, al.length + (q('#rank').clientWidth < 480 ? 3 : 1)] }), yaxis: axis("", { tickvals: ry, ticktext: al.map(a => NAME[a]), range: [-.6, al.length - .4] }), shapes: al.map((a, i) => ({ type: "line", x0: 1.5, x1: M.rank_mean[a], y0: ry[i], y1: ry[i], line: { color: css("--line"), width: 2 }, layer: "below" })) });
      const rv = [...rivals].sort((a, b) => M.rank_mean[a] - M.rank_mean[b]).reverse(), ly = rv.map(a => NAME[a]), B = (j, n, col, tc) => ({ x: rv.map(a => c(a)[j]), y: ly, type: "bar", orientation: "h", name: n, marker: { color: css(col), line: { color: css("--panel"), width: 2 } }, text: rv.map(a => c(a)[j] || ""), textposition: "inside", insidetextanchor: "middle", textangle: 0, textfont: { color: css(tc), size: 13 }, hovertemplate: `%{y}<br>${n} on %{x} functions<extra></extra>` });
      draw(q("#wtl"), [B(0, "better", "--good", "--panel"), B(1, "tied", "--tie", "--ink"), B(2, "worse", "--bad", "--panel")], { barmode: "stack", margin: { l: 104, r: 14, t: 6, b: 46 }, xaxis: axis("Functions", { range: [0, 29] }), yaxis: axis("") });
      const z = rv.map(a => D.functions.map((_, i) => mark(D.compare[a], i)));
      const hm = q("#heat"); hm.style.height = 110 + 26 * rv.length + "px";
      draw(hm, [{ z, x: D.functions.map(f => "f" + f), y: ly, type: "heatmap", zmin: -1, zmax: 1, showscale: false, xgap: 2, ygap: 2, colorscale: [[0, css("--bad")], [.33, css("--bad")], [.34, css("--tie")], [.66, css("--tie")], [.67, css("--good")], [1, css("--good")]],
        customdata: rv.map(a => D.functions.map((f, i) => [pval((corr === "raw" ? D.compare[a].p : D.compare[a].q)[i]), fmt(D.median[0][i]), fmt(D.median[D.algs.indexOf(a)][i]), N(f)])), hovertemplate: "%{customdata[3]}<br>against %{y}: p %{customdata[0]}<br>median %{customdata[1]} against %{customdata[2]}<extra></extra>" },
        { x: z.flatMap(r => r.flatMap((v, i) => v ? ["f" + D.functions[i]] : [])), y: z.flatMap((r, j) => r.flatMap(v => v ? [ly[j]] : [])), text: z.flatMap(r => r.flatMap(v => v ? [v > 0 ? "+" : "−"] : [])), mode: "text", type: "scatter", textfont: { color: css("--panel"), size: 14 }, hoverinfo: "skip" }],
        { margin: { l: 104, r: 10, t: 4, b: 44 }, xaxis: axis("", { tickangle: 0, tickfont: { size: 11.5 }, type: "category", range: [-.5, 28.5], showgrid: false }), yaxis: axis("", { type: "category", showgrid: false, range: [-.5, rv.length - .5] }) }).then(() => { hm.removeAllListeners?.("plotly_click"); hm.on("plotly_click", e => { fid = +String(e.points[0].x).slice(1); location.hash = "study/functions"; }); });
      const x = Array.from({ length: 200 }, (_, i) => (i + 1) / 200);
      draw(q("#ecdf"), [...D.algs].reverse().map(a => ({ x, y: D.ecdf[D.algs.indexOf(a)], type: "scatter", mode: "lines", line: { color: color(a), width: STYLE[a][2], dash: STYLE[a][1] }, hovertemplate: `${NAME[a]}<br>%{x:.0%} of the budget<br>%{y:.1%} of the targets<extra></extra>` })), { xaxis: axis("Share of the evaluation budget", { range: [0, 1], tickformat: ".0%" }), yaxis: axis("Targets reached", { tickformat: ".0%", rangemode: "tozero" }) });
    },

    async functions(D) {
      const F = await api(`study/${d}/${fid}`), i = D.functions.indexOf(fid); if (tab !== "functions") return;
      add(`<section class="sheet"><div class="top"><div class="row mid"><button class="btn" id="prev">Previous</button><label><span class="skip">Function</span><select id="f" style="width:min(70vw,340px)">${D.functions.map(f => `<option value="${f}">${esc(N(f))}</option>`).join("")}</select></label><button class="btn" id="next">Next</button></div>${legend(D.algs)}</div>
      <div class="two"><div><h3>Median error during the run</h3><div class="chart l" id="conv"></div></div><div><h3>Final error of every run</h3><div class="chart l" id="dist"></div></div></div><p>${floorNote} The band holds the middle half of the AGHOA-II runs.</p></section>`);
      add(`<section class="sheet"><h2>AGHOA-II against each method on this function</h2><div class="tbl"><table><thead><tr><th>Method</th><th>Mean error</th><th>SD</th><th>Median</th><th>p</th><th>p, Holm over 29 functions</th><th>Chance that AGHOA-II is better</th></tr></thead><tbody>${D.algs.map((a, k) => { const c = D.compare[a]; return `<tr class="${k ? "" : "me"}"><td>${NAME[a]}</td><td>${fmt(D.mean[k][i])}</td><td>${fmt(D.sd[k][i])}</td><td>${fmt(D.median[k][i])}</td><td>${k ? pval(c.p[i]) : ""}</td><td>${k ? pval(c.q[i]) : ""}</td><td>${k ? pct(c.A[i]) : ""}</td></tr>`; }).join("")}</tbody></table></div><p>The last column is the Vargha–Delaney effect size: the chance that a random AGHOA-II run beats a random run of the other method, with ties counted as half.</p></section>`);
      q("#f").value = fid; const to = f => { fid = f; paint(); }, n = D.functions.length;
      q("#f").onchange = e => to(+e.target.value); q("#prev").onclick = () => to(D.functions[(i + n - 1) % n]); q("#next").onclick = () => to(D.functions[(i + 1) % n]);
      const x = Array.from({ length: 100 }, (_, k) => (2 * k + 2) / 200), tr = [...F.algs].reverse().flatMap(a => band(a, x, F.curves[F.algs.indexOf(a)], a === "aghoa2"));
      const t = median(F.tau), L = curveLayout(tr); if (t < 1) { L.shapes = [{ type: "line", x0: t, x1: t, yref: "paper", y0: 0, y1: 1, line: { color: css("--ink"), width: 1.4, dash: "dash" } }]; L.annotations = [{ x: t, yref: "paper", y: 1, text: "median hand-over", showarrow: false, xanchor: t > .6 ? "right" : "left", xshift: t > .6 ? -6 : 6, yanchor: "top", font: { size: 12.5, color: css("--ink") } }]; }
      draw(q("#conv"), tr, L); const [s, l] = strip(F.algs.map((a, k) => [a, F.errors[k]])); draw(q("#dist"), s, l);
    },

    handover(D) {
      const all = D.tau.flat(), n = all.filter(v => v < 1).length, col = all.filter(v => v < 1), P = D.paired, sm = S.dims[d].paired;
      add(`<section class="sheet"><h2>The hunters collapsed in ${int(n)} of ${int(all.length)} runs</h2><p>Each dot is one AGHOA-II run and marks the share of the budget that was gone when the bees took over. The median over runs with a collapse is <b>${pct(median(col))}</b>. Dots at 100 % are runs without a hand-over.</p><div class="chart l" id="tau"></div></section>`);
      if (P) {
        add(`<section class="sheet"><h2>Same random numbers, with and without bees</h2><div class="split"><div><p>Here both methods use the seeds of the L-SRTDE runs, so each pair is identical until the hand-over. Every difference is the work of the bees.</p>
          <p>The bees improved <b>${sm.better}</b> of ${int(sm.runs)} runs. In ${sm.worse} runs the hunters alone ended lower, by at most ${fmt(sm.max_loss)}.</p><p>Where they improved a run, the median reduction of the error was <b>${pct(sm.rel_gain)}</b>.</p></div><div class="chart l" id="pair"></div></div></section>`);
      } else add(`<section class="sheet"><p>The study has no runs with shared random numbers at d = 50. Choose d = 10 or d = 30 to see them.</p></section>`);
      const x = [], y = []; D.tau.forEach((r, i) => r.forEach((v, k) => { x.push(i + .3 * Math.sin(k * 2.399)); y.push(v); })); const md = D.tau.map(median);
      draw(q("#tau"), [{ x, y, mode: "markers", type: "scatter", marker: { size: 5, color: css("--bee"), opacity: .5 }, hoverinfo: "skip" }, { x: md.flatMap((_, i) => [i - .38, i + .38, null]), y: md.flatMap(v => [v, v, null]), mode: "lines", type: "scatter", line: { color: css("--ink"), width: 3 }, hoverinfo: "skip" }, { x: md.map((_, i) => i), y: md, mode: "markers", type: "scatter", marker: { size: 16, opacity: 0 }, text: D.functions.map(N), hovertemplate: "%{text}<br>median %{y:.0%}<extra></extra>" }],
        { xaxis: axis("Function", { tickvals: D.functions.map((_, i) => i), ticktext: D.functions.map(f => "f" + f), tickangle: 0, tickfont: { size: 11.5 }, range: [-.7, 28.7], showgrid: false }), yaxis: axis("Budget used at the hand-over", { range: [0, 1.04], tickformat: ".0%" }) });
      if (P) {
        const T = { b: [[], [], []], t: [[], [], []] }, z = v => v < FLOOR ? FLOOR : v; P.final.forEach((r, i) => r.forEach((v, k) => { const h = P.hunters[i][k], a = z(v), b = z(h), g = T[b - a > 1e-8 ? "b" : "t"]; g[0].push(b); g[1].push(a); g[2].push(N(D.functions[i])); }));
        const mk = (g, c, s, o, n) => ({ x: g[0], y: g[1], text: g[2], mode: "markers", type: "scatter", marker: { color: css(c), size: s, opacity: o }, hovertemplate: `%{text}<br>hunters only %{x:.3g}<br>with bees %{y:.3g}<extra></extra>` }), hi = Math.log10(Math.max(...T.b[0], ...T.t[0]));
        draw(q("#pair"), [mk(T.t, "--g2", 5, .35), mk(T.b, "--bee", 7.5, .75)], { xaxis: logAxis("Final error, hunters only", -8, hi), yaxis: logAxis("Final error, AGHOA-II", -8, hi), shapes: [{ type: "line", x0: 1e-8, y0: 1e-8, x1: 10 ** hi, y1: 10 ** hi, line: { color: css("--ink"), width: 1.2, dash: "dash" } }], annotations: [{ xref: "paper", yref: "paper", x: .02, y: .98, xanchor: "left", yanchor: "top", showarrow: false, text: "Amber: improved by the bees. Grey: unchanged.", font: { size: 12.5, color: css("--muted") } }] });
      }
    },

    async tables(D) {
      const C = await api("study/classical"); if (tab !== "tables") return;
      const cell = (a, k, i) => { const m = D.mean[k][i], b = Math.min(...D.mean.map(r => r[i])), s = k ? mark(D.compare[a], i) : null; return `<td>${Math.abs(m - b) < 1e-8 ? `<b>${fmt(m)}</b>` : fmt(m)}${k ? s > 0 ? ' <span class="sig w">+</span>' : s < 0 ? ' <span class="sig l">−</span>' : ' <span class="sig t">≈</span>' : ""}</td>`; };
      add(`<section class="sheet"><div class="top"><div style="display:grid;gap:6px"><h2>Mean error at d = ${d}</h2><p>Bold: lowest mean. The signs say whether AGHOA-II is better (+), worse (−) or not distinguishable (≈), Mann–Whitney at 5 %.</p></div><div class="row"><div id="corr"></div><a class="btn" href="/api/study/${d}/csv">Download all runs (CSV)</a></div></div>
      <div class="tbl"><table><thead><tr><th>Function</th>${D.algs.map(a => `<th>${NAME[a]}</th>`).join("")}</tr></thead><tbody>${D.functions.map((f, i) => `<tr><td>${esc(N(f))}</td>${D.algs.map((a, k) => cell(a, k, i)).join("")}</tr>`).join("")}<tr class="me"><td>Better / tied / worse</td><td></td>${D.algs.slice(1).map(a => `<td>${D.compare[a][corr].join(" / ")}</td>`).join("")}</tr></tbody></table></div></section>`);
      const ab = { "lsrtde*": "Hunters only (L-SRTDE)", "ipop*": "Bees only, default first ball (IPOP-CMA-ES)", ipop_lm10: "Bees only, tenfold first ball", aghoa2s_lm1: "AGHOA-II with a default first ball", "aghoa2*": "Both castes at once, adaptive share (AGHOA-II/c)", aghoa2_ad0: "Both castes at once, constant share of one half" };
      add(`<section class="sheet"><h2>What each part contributes</h2><p>AGHOA-II against versions with one part changed: functions better / tied / worse out of 29.</p><div class="tbl"><table><thead><tr><th>Version</th><th>d = 10</th><th>d = 10, Holm</th><th>d = 30</th><th>d = 30, Holm</th></tr></thead><tbody>${Object.entries(ab).map(([k, n]) => `<tr><td>${n}</td>${[10, 30].map(e => ["raw", "holm"].map(c => `<td>${S.ablation[`${k}_${e}`][c].join(" / ")}</td>`).join("")).join("")}</tr>`).join("")}</tbody></table></div></section>`);
      add(`<section class="sheet"><h2>Classical functions at d = 10, median error of 51 runs</h2><div class="tbl"><table><thead><tr><th>Function</th>${C.algs.map(a => `<th>${NAME[a]}</th>`).join("")}</tr></thead><tbody>${C.functions.map((f, i) => `<tr><td>${f}</td>${C.algs.map((_, k) => `<td>${fmt(C.median[k][i] < 1e-8 ? 0 : C.median[k][i])}</td>`).join("")}</tr>`).join("")}</tbody></table></div><p>These functions have their optimum at the center or on the diagonal of the box, which favors methods with a pull toward the center. The CEC functions are shifted and rotated to remove that advantage.</p></section>`);
      seg(q("#corr"), [["raw", "Uncorrected"], ["holm", "Holm-corrected"]], corr, v => { corr = v; paint(); });
    },

    replicate(D) {
      const top = D.runs, nat = meta.native.compiler || meta.native.built; rep.algs = rep.algs.filter(a => D.algs.includes(a)); if (!nat) rep.engine = "python"; rep.runs = Math.min(rep.runs, top);
      add(`<section class="sheet"><h2>Run the study again on this computer</h2><p>Each run uses the random seed of the stored run. The C++ engine is the program that produced the stored results. The Python engine follows the same steps, but rounding differs in the last digits, so some runs take another path and only the statistics should agree.</p>
      <div class="field"><span>Methods</span><div class="chips" id="algs">${D.algs.map(a => `<button type="button" class="chip" data-a="${a}" aria-pressed="${rep.algs.includes(a)}" style="--c:var(${STYLE[a][0]})"><i></i>${NAME[a]}</button>`).join("")}</div></div>
      <div class="field"><span>Functions</span><div class="chips" id="fs">${D.functions.map(f => `<button type="button" class="chip" data-f="${f}" title="${esc(N(f))}" aria-pressed="${rep.functions.includes(f)}">f${f}</button>`).join("")}<button type="button" class="btn" id="all" style="min-height:32px;padding:3px 12px">All</button><button type="button" class="btn" id="none" style="min-height:32px;padding:3px 12px">None</button></div></div>
      <div class="row"><label class="field" style="width:130px"><span>Runs per case</span><input type="number" id="runs" min="1" max="${top}" value="${rep.runs}"></label><div class="field"><span>Engine</span><div id="eng"></div></div></div>
      ${nat ? "" : "<p>The C++ engine needs g++ or clang++, which was not found here.</p>"}
      <div class="row mid"><button class="btn main" id="go">Start replication</button><span class="muted num" id="msg" role="status"></span><a class="btn" id="csv" hidden style="margin-left:auto">Download runs (CSV)</a></div><div class="bar2"><i id="bar"></i></div></section>`);
      const out = add(`<div id="rout" style="display:grid;gap:22px;grid-template-columns:minmax(0,1fr)"></div>`);
      seg(q("#eng"), nat ? [["python", "Python"], ["native", "C++"]] : [["python", "Python"]], rep.engine, v => { rep.engine = v; est(); });
      const est = () => { if (live) return; const n = rep.algs.length * rep.functions.length * rep.runs, s = rep.functions.length * rep.runs * rep.algs.reduce((t, a) => t + CPP[d][a], 0) * (rep.engine === "python" ? 1.4 : 1) / meta.workers; q("#go").disabled = !n; q("#msg").textContent = n ? `${int(n)} runs, roughly ${clock(s)} at the speed of the study’s computer` : "Choose methods and functions."; };
      q("#algs").onclick = e => { const b = e.target.closest(".chip"); if (!b) return; const a = b.dataset.a; rep.algs = D.algs.filter(x => (x === a) !== rep.algs.includes(x)); b.setAttribute("aria-pressed", rep.algs.includes(a)); est(); };
      const fs = v => { rep.functions = v; $$("#fs .chip", body).forEach(b => b.setAttribute("aria-pressed", v.includes(+b.dataset.f))); est(); };
      q("#fs").onclick = e => { const b = e.target.closest(".chip"); if (b) fs(D.functions.filter(x => (x === +b.dataset.f) !== rep.functions.includes(x))); };
      q("#all").onclick = () => fs([...D.functions]); q("#none").onclick = () => fs([]);
      q("#runs").onchange = e => { rep.runs = Math.max(1, Math.min(top, Math.round(+e.target.value) || 1)); e.target.value = rep.runs; est(); };
      const running = on => { q("#go").textContent = on ? "Stop replication" : "Start replication"; q("#go").classList.toggle("main", !on); };
      const show = () => { if (R && R.d === d) result(out); };
      q("#go").onclick = async () => {
        if (live) { live.stop(); return; }
        const t0 = performance.now(); R = { d, algs: [...rep.algs], functions: [...rep.functions], runs: rep.runs, engine: rep.engine, cells: [], stats: null }; out.replaceChildren(); running(true); q("#csv").hidden = true;
        q("#msg").textContent = rep.engine === "native" && !meta.native.built ? "Compiling the C++ engine" : "Starting";
        const P = t => { if (t && q("#msg")) q("#msg").textContent = t; };
        try {
          live = await job("replicate", { d, algs: R.algs, functions: R.functions, runs: R.runs, engine: R.engine }, {
            progress(p) { const s = (performance.now() - t0) / 1000; P(`${int(p.done)} of ${int(p.total)} runs` + (p.done < p.total && p.done > 3 ? `, about ${clock(s / p.done * (p.total - p.done))} left` : "")); if (q("#bar")) q("#bar").style.width = 100 * p.done / p.total + "%"; },
            cell(c) { R.cells.push(c); if (tab === "replicate") show(); }, stats(s) { R.stats = s; if (tab === "replicate") show(); },
            end(e) { const id = live?.id; live = null; if (R.engine === "native" && e.status === "done") meta.native.built = true; if (!q("#go")) return; running(false); if (e.status === "failed") toast(e.message); P(e.status === "done" ? `Finished in ${clock(e.seconds)}` : e.status === "stopped" ? "Stopped" : "Failed"); if (id && R.cells.length) { q("#csv").hidden = false; q("#csv").href = `/api/jobs/${id}/csv`; } }
          });
        } catch (e) { live = null; running(false); toast(e.message); est(); }
      };
      if (live) running(true); else est();
      show();
    }
  };

  function result(out) {
    const c = R.cells, T = R.stats, fl = v => Math.max(v, FLOOR); if (!c.length) return;
    const diff = c.filter(x => x.p < .05).length, same = c.reduce((s, x) => s + x.identical, 0), tot = c.reduce((s, x) => s + x.runs, 0);
    out.innerHTML = `<section class="sheet"><h2>${pct(same / tot, same === tot ? 0 : 1)} of the runs gave the stored error</h2><p>${diff ? `In ${diff} of ${c.length} cases the new and stored samples differ at the 5 % level. About ${(c.length * .05).toFixed(1)} such cases are expected by chance.` : `In none of the ${c.length} cases do the new and stored samples differ at the 5 % level.`}</p>
      <div class="two"><div><h3>Mean error, new against stored</h3><div class="chart" id="agree"></div>${legend(R.algs)}</div><div class="tbl" style="max-height:420px"><table><thead><tr><th>Case</th><th>Same error</th><th>Mean, new</th><th>Mean, stored</th><th>p</th></tr></thead><tbody>${c.map(x => `<tr><td>${NAME[x.alg]}, f${x.fid}</td><td>${x.identical} of ${x.runs}</td><td>${fmt(x.mean)}</td><td>${fmt(x.stored_mean)}</td><td>${pval(x.p)}</td></tr>`).join("")}</tbody></table></div></div></section>
      ${T?.signs ? `<section class="sheet"><h2>Ranks and tests on these ${T.functions.length} functions</h2><div class="tbl"><table><thead><tr><th>Method</th><th>Average rank, new</th><th>Average rank, stored</th><th>${NAME[T.algs[0]]} better / tied / worse, new</th><th>stored</th></tr></thead><tbody>${T.algs.map((a, i) => `<tr><td>${NAME[a]}</td><td>${T.rank_new[i].toFixed(2)}</td><td>${T.rank_stored[i].toFixed(2)}</td><td>${i ? T.signs[a].new.join(" / ") : ""}</td><td>${i ? T.signs[a].stored.join(" / ") : ""}</td></tr>`).join("")}</tbody></table></div><p>Both columns use the same ${T.runs} runs per case. Few runs give fewer significant results than the full study.</p></section>` : ""}`;
    const v = c.flatMap(x => [fl(x.mean), fl(x.stored_mean)]), hi = Math.log10(Math.max(...v)), lo = Math.log10(Math.min(...v));
    draw($("#agree", out), R.algs.map(a => { const k = c.filter(x => x.alg === a); return { x: k.map(x => fl(x.stored_mean)), y: k.map(x => fl(x.mean)), text: k.map(x => N(x.fid)), mode: "markers", type: "scatter", marker: { color: color(a), size: 10, symbol: SYMBOL[a], opacity: .85, line: { width: 1.5, color: color(a) } }, hovertemplate: `${NAME[a]}, %{text}<br>stored %{x:.4g}<br>new %{y:.4g}<extra></extra>` }; }), { xaxis: logAxis("Stored mean error", lo, hi), yaxis: logAxis("New mean error", lo, hi), shapes: [{ type: "line", x0: 10 ** Math.floor(lo), y0: 10 ** Math.floor(lo), x1: 10 ** Math.ceil(hi), y1: 10 ** Math.ceil(hi), line: { color: css("--muted"), width: 1.3, dash: "dash" } }] });
  }
  await paint();
  return { theme: paint, route(r) { tab = TABS.some(t => t[0] === r[0]) ? r[0] : "overview"; paint(); window.scrollTo(0, 0); }, leave() { ++turn; live?.stop(); } };
}
