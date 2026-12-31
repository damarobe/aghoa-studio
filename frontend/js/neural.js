import { $, $$, bindSlider, css, el, esc, fit, fmt, int, job, meta, pct, seg, slider, toast } from "./util.js";
import { axis, draw, logAxis } from "./charts.js";

const WHO = { aghoa2: ["AGHOA-II", "--a1", "solid"], adam: ["Adam", "--a2", "dash"] };
let state = { kind: "spirals", activation: "step", hidden: 8, budget: 40000, noise: .05, seed: 1, lr: .02 }, D = null, live = null;

export async function enter(root) {
  root.append(el(`<div class="page"><header><h1>Train a small network without gradients</h1><p class="muted">AGHOA-II sets every weight of a PyTorch network by comparing losses only. Adam trains the same network by backpropagation. This page is a demonstration and not part of the study.</p></header>
  <section class="sheet"><div class="split"><div>
    <div class="field"><span>Data</span><div id="kind"></div></div>
    <div class="field"><span>Hidden units</span><div id="activation"></div></div>
    ${slider("Number of hidden units", "hidden", 2, 16, 1, state.hidden)}${slider("Budget", "budget", 4000, 120000, 4000, state.budget)}${slider("Noise in the data", "noise", 0, .4, .01, state.noise)}
    <label class="field"><span>Seed</span><input type="number" id="seed" min="0" max="10000" value="${state.seed}"></label>
    <button class="btn main" id="go">Train both</button><p id="msg" role="status"></p>
    <p>A step unit has zero slope almost everywhere. Backpropagation then passes no signal from the data to the first layer, so Adam can fit only the output layer. AGHOA-II needs no slope.</p></div>
    <div style="display:grid;gap:20px"><div class="maps">${Object.entries(WHO).map(([k, w]) => `<div><h3>${w[0]}</h3><p id="${k}-t" class="num">Not trained yet</p><canvas id="${k}-c" role="img" aria-label="Decision map of the network trained by ${w[0]}"></canvas></div>`).join("")}</div>
    <div><h3>Training loss</h3><div class="chart s" id="loss"></div></div>
    <p>Dots are the 200 training points and shading is the predicted class. One Adam step counts as two evaluations, one forward and one backward pass. Accuracy is measured on 400 new points.</p></div></div></section></div>`));
  const q = s => $(s, root);
  if (!meta.torch) { q("#go").disabled = true; q("#msg").innerHTML = "This page needs PyTorch. Install it with <b>pip install torch</b> and restart the server."; }
  seg(q("#kind"), [["spirals", "Spirals"], ["moons", "Moons"], ["rings", "Rings"]], state.kind, v => (state.kind = v));
  seg(q("#activation"), [["tanh", "Tanh"], ["relu", "ReLU"], ["step", "Step"]], state.activation, v => (state.activation = v));
  bindSlider(root, "hidden", h => `${h} units, ${4 * h + 1} weights`, v => (state.hidden = v)); bindSlider(root, "budget", v => int(v) + " evaluations", v => (state.budget = v)); bindSlider(root, "noise", v => v.toFixed(2), v => (state.noise = v));
  q("#seed").onchange = e => { state.seed = Math.min(10000, Math.max(0, Math.round(+e.target.value) || 0)); e.target.value = state.seed; };

  const hex = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, n >> 8 & 255, n & 255]; };
  function map(who) {
    const c = q(`#${who}-c`); if (!c) return;
    const [g, w] = fit(c), s = D?.last[who], n = 56, A = hex(css("--raider")), B = hex(css("--mark")), P = hex(css("--panel"));
    if (s) {
      const im = new ImageData(n, n);
      for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const v = s.grid[(n - 1 - j) * n + i], C = v > .5 ? A : B, a = .12 + .5 * Math.abs(v - .5) * 2, o = 4 * (j * n + i); for (let k = 0; k < 3; k++) im.data[o + k] = P[k] + (C[k] - P[k]) * a; im.data[o + 3] = 255; }
      const t = document.createElement("canvas"); t.width = t.height = n; t.getContext("2d").putImageData(im, 0, 0); g.imageSmoothingEnabled = true; g.drawImage(t, 0, 0, w, w);
    }
    for (const [x, y, k] of D?.points || []) {
      const X = (x + 2) / 4 * w, Y = (2 - y) / 4 * w; g.beginPath(); if (k) g.arc(X, Y, 3.6, 0, 7); else g.rect(X - 3.1, Y - 3.1, 6.2, 6.2);
      g.fillStyle = css(k ? "--raider" : "--mark"); g.fill(); g.strokeStyle = css("--panel"); g.lineWidth = 1; g.stroke();
    }
    if (s) q(`#${who}-t`).innerHTML = `Loss <b>${fmt(s.loss)}</b>, accuracy <b>${pct(s.test, 1)}</b> on new points`;
  }
  function loss() {
    if (!D) return;
    const T = [], v = []; for (const [k, [n, c, dash]] of Object.entries(WHO)) { const S = D.steps[k].filter(s => s.fe > 0); if (!S.length) continue; v.push(...S.map(s => s.loss)); T.push({ x: S.map(s => s.fe), y: S.map(s => s.loss), type: "scatter", mode: "lines", line: { color: css(c), width: 2.8, dash }, hovertemplate: `${n}<br>%{x:,} evaluations<br>loss %{y:.3g}<extra></extra>` }); }
    if (!v.length) return;
    draw(q("#loss"), T, { xaxis: axis("Network evaluations", { range: [0, D.budget], tickformat: "," }), yaxis: logAxis("Loss", Math.log10(Math.min(...v)), Math.log10(Math.max(...v))), annotations: Object.entries(WHO).filter(([k]) => D.steps[k].length > 1).map(([k, [n, c, dash]], i) => ({ xref: "paper", yref: "paper", x: 1, y: 1 - i * .1, xanchor: "right", yanchor: "top", showarrow: false, text: `${dash === "dash" ? "Dashed" : "Solid"}: ${n}`, font: { size: 13, color: css("--ink") } })) });
  }
  const paint = () => { map("aghoa2"); map("adam"); loss(); };
  const running = on => { q("#go").textContent = on ? "Stop training" : "Train both"; q("#go").classList.toggle("main", !on); };
  q("#go").onclick = async () => {
    if (live) { live.stop(); return; }
    D = { points: [], last: {}, steps: { aghoa2: [], adam: [] }, budget: state.budget }; running(true); q("#msg").textContent = "AGHOA-II is training";
    for (const k in WHO) q(`#${k}-t`).textContent = "Waiting";
    try {
      live = await job("neural", state, {
        start(s) { D.points = s.points; paint(); },
        step(s) { D.steps[s.who].push(s); D.last[s.who] = s; if (q("#msg")) { q("#msg").textContent = `${WHO[s.who][0]}: ${int(s.fe)} of ${int(D.budget)} evaluations`; map(s.who); loss(); } },
        end(e) { live = null; if (!q("#msg")) return; running(false); q("#msg").textContent = e.status === "done" ? "Finished" : e.status === "stopped" ? "Stopped" : ""; if (e.status === "failed") toast(e.message); }
      });
    } catch (e) { live = null; running(false); q("#msg").textContent = ""; toast(e.message); }
  };
  const ro = new ResizeObserver(() => { map("aghoa2"); map("adam"); }); ro.observe(q("#aghoa2-c"));
  if (D) paint(); else if (meta.torch) q("#go").click();
  return { theme: paint, leave() { live?.stop(); ro.disconnect(); } };
}
