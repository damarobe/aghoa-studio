import { $, $$, api, bindSlider, css, el, esc, fit, fmt, int, meta, pct, pow10, seg, slider, toast } from "./util.js";
import { alpha } from "./charts.js";
import { Scene } from "./scene.js";

const METHODS = [["aghoa2", "AGHOA-II"], ["aghoa2c", "AGHOA-II/c"], ["lsrtde", "Hunters only"], ["ipop", "Bees only"]];
const ICON = { play: '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3l12 7-12 7z"/></svg>', pause: '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3h4v14H5zM11 3h4v14h-4z"/></svg>' };
const KEY = `<span><svg viewBox="0 0 12 12"><circle cx="6" cy="6" r="4.6" fill="var(--raider)" stroke="var(--ink)" stroke-width="1.4"/></svg>Raiders</span>
<span><svg viewBox="0 0 12 12"><circle cx="6" cy="6" r="4.2" fill="none" stroke="var(--mark)" stroke-width="2.4"/></svg>Marks</span>
<span><svg viewBox="0 0 12 12"><path d="M6 .8l4.600 2.600v5.200L6 11.200 1.400 8.600V3.400z" fill="var(--bee-fill)" stroke="var(--ink)" stroke-width="1.3"/></svg>Bees</span>
<span><svg viewBox="0 0 12 12"><ellipse cx="6" cy="6" rx="5" ry="3.600" fill="none" stroke="var(--bee-fill)" stroke-width="2"/></svg>Heat ball, 1σ and 2σ</span>
<span><svg viewBox="0 0 12 12"><path d="M2 2l8 8M10 2l-8 8" stroke="var(--ink)" stroke-width="1.8"/></svg>Optimum</span>`;
let state = { suite: 1, fid: 3, d: 2, mult: 4000, method: "aghoa2", seed: 38, n0: 20, lam1: 10, study_run: "", formula: "sum(x**2 - 10*cos(2*pi*x) + 10)", lo: -5, hi: 5 };

export async function enter(root) {
  root.append(el(`<div class="sim">
  <aside class="side left" aria-label="Settings">
    <label class="field"><span>Test problems</span><select id="suite"></select></label>
    <label class="field" id="ffid"><span>Function</span><select id="fid"></select></label>
    <div id="fform" hidden style="display:grid;gap:10px">
      <label class="field"><span>Formula to minimize</span><input type="text" id="formula" spellcheck="false" autocomplete="off"></label>
      <div class="row"><label class="field" style="flex:1"><span>From</span><input type="number" id="lo" step="any"></label><label class="field" style="flex:1"><span>To</span><input type="number" id="hi" step="any"></label></div>
      <p class="muted" style="font-size:.85rem">x is the point, i the coordinate number, d the dimension. Functions: sin, cos, tan, exp, log, sqrt, abs, tanh, floor, sign, sum, prod, mean, max, min.</p>
    </div>
    <label class="field"><span>Dimension</span><select id="d"></select></label>
    <div class="field"><span>Method</span><div id="method"></div></div>
    <label class="field"><span>Budget</span><select id="mult"></select></label>
    <div class="row"><label class="field" style="flex:1"><span>Seed</span><input type="number" id="seed" min="0" step="1"></label><button class="btn" id="reseed">New seed</button></div>
    <label class="field" id="fstudy"><span>Repeat a run of the study</span><select id="study_run"></select></label>
    <details><summary>Parameters</summary><div style="display:grid;gap:12px">
      ${slider("Hunters at the start", "n0", 4, 40, 1, 20)}${slider("First ball, multiple of the default size", "lam1", 1, 40, 1, 10)}
      <button class="btn" id="reset">Use the values of the paper</button></div></details>
  </aside>
  <section class="stage" aria-label="Simulation">
    <div class="view" id="view"><canvas aria-label="Relief map of the objective with the two castes. Drag to turn, scroll to zoom."></canvas>
      <div class="title"><h1 id="name"></h1><p id="about"></p></div>
      <div class="cam"><div id="cam"></div></div></div>
    <div class="key">${KEY}</div>
    <div class="time"><div class="head"><button class="play" id="play" aria-label="Play">${ICON.play}</button><div id="speed"></div><div class="now" id="now"></div></div>
      <canvas id="curve" tabindex="0" role="slider" aria-label="Evaluations" aria-valuemin="0"></canvas></div>
  </section>
  <aside class="side right" aria-label="Telemetry" id="tele"></aside></div>`));

  const q = s => $(s, root), view = q("#view");
  let scene = null, run = null, t = 0, playing = false, raf = 0, last = 0, speed = 1, serial = 0, timer;
  try { scene = new Scene($("canvas", view), view); } catch (e) { view.append(el(`<div class="empty" style="position:absolute;inset:60px">${esc(e.message)}</div>`)); }

  // ---------- controls ----------
  q("#suite").innerHTML = meta.catalogue.map(s => `<option value="${s.suite}">${esc(s.name)}</option>`).join("") + '<option value="own">Your own formula</option>';
  const cat = () => meta.catalogue.find(s => s.suite == state.suite);
  function sync() {
    const own = state.suite === "own", c = cat(), dims = own ? [2, 3, 5, 10, 20, 30] : c.dims;
    if (!own && !c.functions.some(f => f.id === state.fid)) state.fid = c.functions[0].id;
    if (!dims.includes(state.d)) state.d = dims[0];
    const f = own ? null : c.functions.find(f => f.id === state.fid);
    if (f && state.d === 2 && !f.d2) state.d = dims.find(d => d > 2);
    q("#suite").value = state.suite;
    q("#ffid").hidden = own; q("#fform").hidden = !own;
    if (!own) q("#fid").innerHTML = c.functions.map(f => `<option value="${f.id}">${esc(f.name)}</option>`).join("");
    q("#fid").value = state.fid;
    q("#d").innerHTML = dims.filter(d => d > 2 || own || f.d2).map(d => `<option>${d}</option>`).join(""); q("#d").value = state.d;
    if (own && !["aghoa2", "lsrtde"].includes(state.method)) state.method = "aghoa2";
    q("#method").innerHTML = "";
    const M = METHODS.filter(m => !own || m[0] === "aghoa2" || m[0] === "lsrtde");
    q("#method").innerHTML = `<select aria-label="Method">${M.map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}</select>`;
    const ms = q("#method select"); ms.value = state.method; ms.onchange = () => { state.method = ms.value; changed(); };
    q("#mult").innerHTML = [1000, 2000, 4000, 10000].map(m => `<option value="${m}">${int(m * state.d)} evaluations</option>`).join(""); q("#mult").value = state.mult;
    const st = state.suite === 17 && state.d >= 10 && state.mult === 10000 && state.method !== "ipop" && state.n0 == 20 && state.lam1 == 10;
    q("#fstudy").hidden = !st;
    if (!st) state.study_run = "";
    q("#study_run").innerHTML = '<option value="">No, use the seed above</option>' + Array.from({ length: state.d === 50 ? 25 : 51 }, (_, i) => `<option value="${i}">Run ${i + 1}</option>`).join(""); q("#study_run").value = state.study_run;
    for (const k of ["seed", "formula", "lo", "hi"]) if (document.activeElement !== q("#" + k)) q("#" + k).value = state[k];
    q("#seed").disabled = q("#reseed").disabled = state.study_run !== "";
  }
  function changed() { sync(); clearTimeout(timer); timer = setTimeout(start, 180); }
  q("#suite").onchange = e => { state.suite = e.target.value === "own" ? "own" : +e.target.value; if (state.suite === 17) state.mult = 10000; changed(); };
  q("#fid").onchange = e => { state.fid = +e.target.value; changed(); };
  q("#d").onchange = e => { state.d = +e.target.value; if (state.d > 2) state.mult = 10000; changed(); };
  q("#mult").onchange = e => { state.mult = +e.target.value; changed(); };
  q("#study_run").onchange = e => { state.study_run = e.target.value; changed(); };
  for (const k of ["seed", "lo", "hi"]) q("#" + k).onchange = e => { const v = +e.target.value; if (e.target.value !== "" && isFinite(v)) { state[k] = k === "seed" ? Math.max(0, Math.round(v)) : v; changed(); } };
  q("#formula").onchange = e => { state.formula = e.target.value; changed(); };
  q("#reseed").onclick = () => { state.seed = 1 + Math.floor(Math.random() * 99999); changed(); };
  const n0 = bindSlider(root, "n0", v => `${v} per dimension`, v => { state.n0 = v; changed(); }), l1 = bindSlider(root, "lam1", v => v + "×", v => { state.lam1 = v; changed(); });
  const put = () => { n0.value = state.n0; l1.value = state.lam1; n0.dispatchEvent(new Event("input")); l1.dispatchEvent(new Event("input")); };
  n0.value = state.n0; l1.value = state.lam1; q("#n0-o").textContent = state.n0 + " per dimension"; q("#lam1-o").textContent = state.lam1 + "×";
  q("#reset").onclick = () => { state.n0 = 20; state.lam1 = 10; put(); };
  seg(q("#cam"), [["relief", "Relief"], ["map", "Map"]], "relief", v => { if (scene) { scene.flatTo = v === "map" ? 1 : 0; scene.dirty(); } });
  seg(q("#speed"), [[.5, "0.5×"], [1, "1×"], [2, "2×"], [4, "4×"]], speed, v => (speed = +v));

  // ---------- run ----------
  async function start() {
    const id = ++serial, own = state.suite === "own";
    view.classList.add("busy");
    try {
      const body = { d: state.d, budget: state.mult * state.d, method: state.method, seed: state.seed, n0: state.n0, lam1: state.lam1 };
      if (own) Object.assign(body, { formula: state.formula, lo: state.lo, hi: state.hi }); else Object.assign(body, { suite: state.suite, fid: state.fid });
      if (state.study_run !== "") body.study_run = +state.study_run;
      const r = await api("simulate", body);
      if (id !== serial || !root.contains(view)) return;
      run = r; t = 0;
      scene?.setRun(run);
      q("#name").textContent = run.name;
      q("#about").textContent = run.d === 2 ? (own ? "Height is the value of your formula." : "Height is the error, the distance to the best possible value.") + (scene?.stretched ? " Low ground is stretched." : "") + (state.suite === 1 && state.fid === 3 && state.seed === 38 && state.method === "aghoa2" && state.mult === 4000 && state.n0 == 20 ? " Seed 38 was picked because the hunters settle in the wrong valley here and the bees find the right one." : "")
        : `A slice through the best point of a ${run.d}-dimensional run. Its axes are the two main directions of the search, which hold ${pct(run.plane[0] + run.plane[1])} of the spread. Agents stand at their own value, so they can float above the slice.${run.surface.inside ? " The faded part lies outside the search box." : ""}`;
      telemetry(); play(true);
    } catch (e) { if (id === serial) toast(e.message); }
    if (id === serial) view.classList.remove("busy");
  }

  // ---------- playback ----------
  const N = () => run.frames.length - 1;
  function play(on) {
    playing = on && !!run;
    q("#play").innerHTML = playing ? ICON.pause : ICON.play; q("#play").setAttribute("aria-label", playing ? "Pause" : "Play");
    cancelAnimationFrame(raf); last = 0;
    if (playing) { if (t >= N()) t = 0; raf = requestAnimationFrame(tick); }
    show();
  }
  function tick(now) {
    if (last) t = Math.min(N(), t + (now - last) / 1000 * speed * Math.max(5, N() / 22));
    last = now; show();
    if (t >= N()) play(false); else if (playing) raf = requestAnimationFrame(tick);
  }
  q("#play").onclick = () => play(!playing);
  const cv = q("#curve");
  let geo = null;
  function seek(e) {
    if (!run || !geo) return;
    const r = cv.getBoundingClientRect(), fe = (e.clientX - r.left - geo.l) / geo.w * run.budget, R = run.rows.fe;
    let b = 0; run.frames.forEach((f, i) => { if (Math.abs(R[f.i] - fe) < Math.abs(R[run.frames[b].i] - fe)) b = i; });
    t = b; if (playing) play(false); show();
  }
  cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); seek(e); cv.onpointermove = seek; };
  cv.onpointerup = cv.onpointercancel = () => (cv.onpointermove = null);
  const keys = e => {
    if (!run || /INPUT|SELECT|BUTTON|SUMMARY/.test(document.activeElement?.tagName)) return;
    const s = { ArrowRight: 1, ArrowLeft: -1, PageUp: 10, PageDown: -10 }[e.key];
    if (e.key === " ") { e.preventDefault(); play(!playing); }
    else if (s) { e.preventDefault(); if (playing) play(false); t = Math.max(0, Math.min(N(), Math.round(t) + s)); show(); }
    else if (e.key === "Home" || e.key === "End") { e.preventDefault(); if (playing) play(false); t = e.key === "Home" ? 0 : N(); show(); }
  };
  addEventListener("keydown", keys);

  function show() {
    if (!run) return;
    scene?.setTime(t);
    const i = run.frames[Math.floor(t)].i, R = run.rows, ph = R.phase[i];
    q("#now").innerHTML = `${int(R.fe[i])} evaluations, best value ${fmt(R.best[i])}. ` + (ph === 0 ? (i ? `Hunters: ${int(R.N[i])} raiders, ${pct(R.sr[i])} of the raids succeeded.` : "The hunters are placed at random.") : ph === 1 ? `Heat ball ${R.ball[i]}: ${R.lam[i]} bees per generation.` : `Both castes. The bees hold ${pct(R.share[i])} of the evaluations.`);
    timeline(); minis.forEach(m => m(i));
  }

  // ---------- the convergence curve is the timeline ----------
  function timeline() {
    const [g, w, h] = fit(cv), R = run.rows, B = run.budget, l = 52, r = 14, top = 20, bot = h - 22, X = f => l + f / B * (w - l - r);
    geo = { l, w: w - l - r };
    const fin = R.best.filter(v => v !== null), off = Math.min(...fin) < 0 ? Math.min(...fin) - 1e-12 : 0, val = R.best.map(v => Math.log10(Math.max(v - off, 1e-15)));
    let lo = Math.floor(Math.min(...val)), hi = Math.ceil(Math.max(...val)); if (hi - lo < 1) hi = lo + 1;
    const Y = v => top + (hi - v) / (hi - lo) * (bot - top), ink = css("--ink"), mut = css("--muted"), line = css("--line");
    g.font = "12.5px Hanken, sans-serif"; g.textBaseline = "middle";
    // zones
    const last = R.fe.at(-1), tau = run.tau, zones = run.method === "ipop" ? [["b", 0, last]] : run.method === "aghoa2c" ? [["r", 0, B * .1], ["both", B * .1, last]] : tau ? [["r", 0, tau], ["b", tau, last]] : [["r", 0, last]];
    for (const [k, a, b] of zones) { g.fillStyle = k === "both" ? alpha(css("--mark"), .1) : alpha(css(k === "r" ? "--raider" : "--bee-fill"), k === "r" ? .1 : .2); g.fillRect(X(a), top, X(b) - X(a), bot - top); }
    g.strokeStyle = line; g.fillStyle = mut; g.lineWidth = 1; g.textAlign = "right";
    const st = Math.ceil((hi - lo) / 4);
    for (let v = lo; v <= hi; v += st) { g.beginPath(); g.moveTo(l, Y(v)); g.lineTo(w - r, Y(v)); g.stroke(); g.fillText(v === 0 ? "1" : v === 1 ? "10" : pow10(v), l - 7, Y(v)); }
    g.textAlign = "center";
    for (let k = 0; k <= 4; k++) { g.textAlign = k === 0 ? "left" : k === 4 ? "right" : "center"; g.fillText(k ? int(B * k / 4) : w > 560 ? "0 evaluations" : "0", X(B * k / 4), h - 9); }
    for (const b of run.balls) { g.strokeStyle = alpha(css("--bee"), .8); g.beginPath(); g.moveTo(X(b.fe), bot - 9); g.lineTo(X(b.fe), bot); g.stroke(); }
    // curve, step-wise; the part already played is bold
    const at = R.fe[run.frames[Math.floor(t)].i];
    const path = until => { g.beginPath(); g.moveTo(X(R.fe[0]), Y(val[0])); for (let i = 1; i < val.length && R.fe[i] <= until; i++) { g.lineTo(X(R.fe[i]), Y(val[i - 1])); g.lineTo(X(R.fe[i]), Y(val[i])); } g.stroke(); };
    g.lineJoin = "round"; g.strokeStyle = alpha(ink, .28); g.lineWidth = 2; path(Infinity); g.strokeStyle = ink; g.lineWidth = 2.6; path(at);
    // labels
    g.fillStyle = ink; g.textAlign = "left"; g.font = "600 12.5px Hanken, sans-serif";
    const tag = (s, a, b) => { if (X(b) - X(a) > g.measureText(s).width + 12) g.fillText(s, X(a) + 6, 9); };
    for (const [k, a, b] of zones) tag(k === "r" ? "Hunters" : k === "b" ? "Bees" : "Hunters and bees", a, b);
    if (tau) { g.strokeStyle = ink; g.setLineDash([4, 3]); g.lineWidth = 1.4; g.beginPath(); g.moveTo(X(tau), 2); g.lineTo(X(tau), bot); g.stroke(); g.setLineDash([]); }
    g.strokeStyle = css("--accent"); g.lineWidth = 2; g.beginPath(); g.moveTo(X(at), top - 4); g.lineTo(X(at), bot); g.stroke();
    g.fillStyle = css("--accent"); g.beginPath(); g.arc(X(at), Y(val[run.frames[Math.floor(t)].i]), 5.5, 0, 7); g.fill(); g.strokeStyle = css("--panel"); g.lineWidth = 2; g.stroke();
    cv.setAttribute("aria-valuemax", B); cv.setAttribute("aria-valuenow", at);
  }

  // ---------- telemetry ----------
  let minis = [];
  function telemetry() {
    const box = q("#tele"), R = run.rows, hunt = run.method !== "ipop", bees = R.lam.some(v => v !== null), both = run.method === "aghoa2c";
    minis = []; box.innerHTML = "";
    box.append(el(`<div class="facts"><div><b>${fmt(run.best)}</b>${state.suite === "own" ? "lowest value found" : "final error"}</div><div><b>${both ? run.balls.length : run.method === "ipop" ? run.balls.length : run.tau ? pct(run.tau / run.budget) : "none"}</b>${both || run.method === "ipop" ? "heat balls finished" : run.method === "lsrtde" ? "hand-over, hunters only" : run.tau ? "of the budget used at the hand-over" : "hand-over, the hunters never collapsed"}</div></div>`));
    const add = (title, note, series, o = {}) => {
      const n = el(`<div class="tele"><div class="t"><span>${title}</span><b></b></div><canvas></canvas><div class="n">${note}</div></div>`); box.append(n);
      minis.push(mini($("canvas", n), $("b", n), series, o));
    };
    if (hunt) {
      const fc = R.rho.map(v => v === null ? null : 2 / (3 + Math.min(1, v)));
      add("Raid strength F", `<i style="--c:var(--raider)"></i>mean of F <i style="--c:var(--muted);margin-left:8px"></i>neutral value, above it the swarm spreads`, [[fc, "--muted", 1.6, [4, 3]], [R.mF, "--raider", 2.4]], { show: v => v.toFixed(2), min: .35, max: .8 });
      add("Spread after one mutation", `<i style="--c:var(--raider)"></i>measured <i style="--c:var(--mark);margin-left:8px"></i>predicted by the contraction law, 1 is neutral`, [[R.kpred, "--mark", 3.4], [R.kmeas, "--raider", 1.5]], { show: v => v.toFixed(2), min: 0, ref: 1, clip: 2.2 });
      add("Successful raids", "Share of raids that did not make the raider worse.", [[R.sr, "--raider", 2]], { show: v => pct(v), min: 0 });
    }
    if (both) add("Share of the bees", "Moves toward the caste that found the latest improvements.", [[R.share, "--bee", 2.2]], { show: v => pct(v), min: 0, max: 1 });
    if (bees) {
      add("Width of the heat ball", "Longest 1σ half-axis, log scale. A ball that has shrunk to nothing is replaced by a new one.", [[R.sigma, "--bee", 2]], { show: v => fmt(v), log: true });
      add("Bees per generation", "Doubles with each new ball while the budget allows it.", [[R.lam, "--bee", 2]], { show: v => int(v), min: 0 });
    } else if (hunt) add("Number of raiders", "Shrinks linearly to four.", [[R.N, "--raider", 2]], { show: v => int(v), min: 0 });
  }
  function mini(c, out, series, o) {
    const main = series.at(-1)[0], tf = v => v === null ? null : o.log ? Math.log10(Math.max(v, 1e-16)) : o.clip ? Math.min(v, o.clip) : v;
    const S = series.map(s => s[0].map(tf)), all = S.flat().filter(v => v !== null);
    let lo = Math.min(...all), hi = Math.max(...all); if (o.min !== undefined) lo = Math.min(o.min, lo); if (o.max !== undefined) hi = Math.max(o.max, hi); if (hi - lo < 1e-9) hi = lo + 1;
    return i => {
      const [g, w, h] = fit(c), X = f => f / run.budget * w, Y = v => 3 + (hi - v) / (hi - lo) * (h - 6);
      g.strokeStyle = css("--line"); g.lineWidth = 1; g.strokeRect(.5, .5, w - 1, h - 1);
      if (o.ref !== undefined) { g.beginPath(); g.moveTo(0, Y(o.ref)); g.lineTo(w, Y(o.ref)); g.strokeStyle = css("--muted"); g.stroke(); }
      S.forEach((s, k) => {
        g.strokeStyle = css(series[k][1]); g.lineWidth = series[k][2]; g.setLineDash(series[k][3] || []); g.beginPath(); let pen = false;
        s.forEach((v, j) => { if (v === null) { pen = false; return; } pen ? g.lineTo(X(run.rows.fe[j]), Y(v)) : g.moveTo(X(run.rows.fe[j]), Y(v)); pen = true; }); g.stroke();
      });
      g.setLineDash([]); g.strokeStyle = css("--ink"); g.lineWidth = 1.2; g.beginPath(); g.moveTo(X(run.rows.fe[i]), 0); g.lineTo(X(run.rows.fe[i]), h); g.stroke();
      out.textContent = main[i] === null ? "\u2013" : o.show(main[i]);
    };
  }
  const ro = new ResizeObserver(() => run && show()); ro.observe(cv);
  sync(); start();
  return {
    theme() { scene?.theme(); show(); },
    leave() { ++serial; playing = false; cancelAnimationFrame(raf); removeEventListener("keydown", keys); ro.disconnect(); scene?.destroy(); }
  };
}
