import { $, $$, clock, el, esc, fmt, int, job, meta, pct, pval, quant, toast } from "./util.js";
import { NAME, STYLE, band, curveLayout, draw, floorNote, legend, strip } from "./charts.js";

let state = { suite: 17, fid: 10, d: 10, mult: 10000, runs: 15, seed: 0, algs: ["aghoa2", "lsrtde", "jso", "ipop", "pso", "gwo"] };
let data = null, live = null;

export async function enter(root) {
  root.append(el(`<div class="page"><header><h1>Race the optimizers</h1><p class="muted">Every method gets the same number of evaluations. Runs differ in their random numbers, so repeat them often enough to see the spread. Seed 0 with the full budget repeats the first runs of the study.</p></header>
  <section class="sheet"><div class="row">
    <label class="field" style="flex:1 1 170px"><span>Test problems</span><select id="suite"></select></label><label class="field" style="flex:2 1 230px"><span>Function</span><select id="fid"></select></label>
    <label class="field" style="flex:0 1 100px"><span>Dimension</span><select id="d"></select></label><label class="field" style="flex:1 1 150px"><span>Evaluations per run</span><select id="mult"></select></label>
    <label class="field" style="flex:0 1 90px"><span>Runs</span><input type="number" id="runs" min="1" max="51"></label><label class="field" style="flex:0 1 90px"><span>Seed</span><input type="number" id="seed" min="0" max="10000"></label></div>
    <div class="chips" id="algs" role="group" aria-label="Methods"></div>
    <div class="row mid"><button class="btn main" id="go">Start race</button><span class="muted num" id="msg" role="status"></span><a class="btn" id="csv" hidden style="margin-left:auto">Download runs (CSV)</a></div><div class="bar2"><i id="bar"></i></div></section>
  <div id="out"></div></div>`));
  const q = s => $(s, root), cat = () => meta.catalogue.find(s => s.suite == state.suite);
  q("#suite").innerHTML = meta.catalogue.map(s => `<option value="${s.suite}">${esc(s.name)}</option>`).join("");
  function sync() {
    const c = cat(); if (!c.functions.some(f => f.id === state.fid)) state.fid = c.functions[0].id; if (!c.dims.includes(state.d)) state.d = 10;
    q("#suite").value = state.suite; q("#fid").innerHTML = c.functions.map(f => `<option value="${f.id}">${esc(f.name)}</option>`).join(""); q("#fid").value = state.fid;
    const f = c.functions.find(f => f.id === state.fid); q("#d").innerHTML = c.dims.filter(d => d > 2 || f.d2).map(d => `<option>${d}</option>`).join(""); if (state.d === 2 && !f.d2) state.d = 10; q("#d").value = state.d;
    q("#mult").innerHTML = [1000, 2000, 5000, 10000].map(m => `<option value="${m}">${int(m * state.d)}</option>`).join(""); q("#mult").value = state.mult; q("#runs").value = state.runs; q("#seed").value = state.seed;
    q("#algs").innerHTML = Object.keys(meta.algorithms).map(a => `<button type="button" class="chip" data-a="${a}" aria-pressed="${state.algs.includes(a)}" style="--c:var(${STYLE[a][0]})"><i></i>${NAME[a]}</button>`).join("");
  }
  q("#suite").onchange = e => { state.suite = +e.target.value; sync(); }; q("#fid").onchange = e => { state.fid = +e.target.value; sync(); }; q("#d").onchange = e => { state.d = +e.target.value; sync(); };
  q("#mult").onchange = e => (state.mult = +e.target.value);
  q("#runs").onchange = e => { state.runs = Math.min(51, Math.max(1, Math.round(+e.target.value) || 1)); e.target.value = state.runs; }; q("#seed").onchange = e => { state.seed = Math.min(10000, Math.max(0, Math.round(+e.target.value) || 0)); e.target.value = state.seed; };
  q("#algs").onclick = e => { const b = e.target.closest(".chip"); if (!b) return; const a = b.dataset.a; state.algs = state.algs.includes(a) ? state.algs.filter(x => x !== a) : Object.keys(meta.algorithms).filter(x => x === a || state.algs.includes(x)); b.setAttribute("aria-pressed", state.algs.includes(a)); };

  function skeleton() {
    q("#out").innerHTML = `<div style="display:grid;gap:22px"><section class="sheet"><div class="top"><h2>${esc(data.title)}</h2>${legend(data.algs)}</div><div class="two"><div><h3>Median error during the run</h3><div class="chart" id="conv"></div></div><div><h3>Final error of every run</h3><div class="chart" id="dist"></div></div></div><p>${floorNote} Bands hold the middle half of the runs; the thick tick is the median.</p></section><section class="sheet" id="tab" hidden></section></div>`;
  }
  let wait = 0;
  const later = () => { if (!wait) wait = setTimeout(() => { wait = 0; paint(); }, 350); };
  function paint() {
    if (!data || !q("#conv")) return;
    const tr = [];
    for (const a of [...data.algs].reverse()) {
      const C = data.curves[a]; if (!C?.length) continue;
      const n = C[0].length, x = Array.from({ length: n }, (_, i) => (2 * i + 2) / 200), Q = [[], [], []];
      for (let i = 0; i < n; i++) { const s = C.map(c => c[i]).sort((p, r) => p - r); [.25, .5, .75].forEach((p, k) => Q[k].push(quant(s, p))); }
      tr.push(...band(a, x, Q, C.length > 3 && (a === "aghoa2" || data.algs.length < 4)));
    }
    if (tr.length) { draw(q("#conv"), tr, curveLayout(tr)); const [t, l] = strip(data.algs.filter(a => data.err[a]?.length).map(a => [a, data.err[a]])); draw(q("#dist"), t, l); }
    if (data.stats) table();
  }
  function table() {
    const S = data.stats, ref = S.reference, best = Math.min(...S.rows.map(r => r.mean)), n = q("#tab"); n.hidden = false;
    n.innerHTML = `<div class="top"><h2>Results of ${S.runs} runs</h2></div><div class="tbl"><table><thead><tr><th>Method</th><th>Mean error</th><th>SD</th><th>Median</th><th>Best</th><th>Solved</th><th>p, corrected</th><th>${NAME[ref]} is</th></tr></thead><tbody>${[...S.rows].sort((a, b) => a.mean - b.mean).map(r => `<tr class="${r.alg === ref ? "me" : ""}"><td>${NAME[r.alg]}</td><td>${r.mean === best ? "<b>" + fmt(r.mean) + "</b>" : fmt(r.mean)}</td><td>${fmt(r.sd)}</td><td>${fmt(r.median)}</td><td>${fmt(r.best)}</td><td>${pct(r.solved)}</td><td>${r.alg === ref ? "" : pval(r.q)}</td><td>${r.alg === ref ? "" : r.q < .05 && r.dir ? r.dir > 0 ? '<span class="sig w">better</span>' : '<span class="sig l">worse</span>' : '<span class="sig t">not distinguishable</span>'}</td></tr>`).join("")}</tbody></table></div><p>Two-sided Mann–Whitney tests of ${NAME[ref]} against each other method, with Holm’s correction for ${S.rows.length - 1} comparison${S.rows.length > 2 ? "s" : ""}.${S.runs < 10 ? " With so few runs only large differences can be detected." : ""}</p>`;
  }
  const running = on => { q("#go").textContent = on ? "Stop race" : "Start race"; q("#go").classList.toggle("main", !on); };
  q("#go").onclick = async () => {
    if (live) { live.stop(); return; }
    if (!state.algs.length) { toast("Choose at least one method."); return; }
    const t0 = performance.now(), algs = [...state.algs];
    data = { algs, title: `${q("#fid").selectedOptions[0].text}, d = ${state.d}`, err: {}, curves: {}, stats: null };
    skeleton(); running(true); q("#csv").hidden = true; q("#bar").style.width = 0; q("#msg").textContent = "Starting";
    try {
      live = await job("race", { algs, suite: state.suite, fid: state.fid, d: state.d, budget: state.mult * state.d, runs: state.runs, seed: state.seed }, {
        run(r) {
          (data.err[r.alg] ??= []).push(r.error); (data.curves[r.alg] ??= []).push(r.curve); later();
          const s = (performance.now() - t0) / 1000; if (q("#msg")) { q("#msg").textContent = `${r.done} of ${r.total} runs` + (r.done > 3 && r.done < r.total ? `, about ${clock(s / r.done * (r.total - r.done))} left` : ""); q("#bar").style.width = 100 * r.done / r.total + "%"; }
        },
        stats(s) { data.stats = s; later(); },
        end(e) {
          data.id = live?.id; live = null; if (!q("#msg")) return; running(false);
          if (e.status === "failed") toast(e.message);
          q("#msg").textContent = e.status === "done" ? `Finished in ${clock(e.seconds)}` : e.status === "stopped" ? "Stopped" : "Failed";
          if (data.id && e.status !== "failed") { q("#csv").hidden = false; q("#csv").href = `/api/jobs/${data.id}/csv`; } later();
        }
      });
    } catch (e) { live = null; running(false); q("#msg").textContent = ""; toast(e.message); }
  };
  sync();
  if (data) { skeleton(); paint(); } else q("#go").click();
  return { theme: () => paint(), leave() { live?.stop(); clearTimeout(wait); } };
}
