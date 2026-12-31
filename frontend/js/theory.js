import { $, api, bindSlider, css, el, pct, slider } from "./util.js";
import { axis, draw } from "./charts.js";

const CHI = 0.2172336282;
let measured = {};

export async function enter(root) {
  root.append(el(`<div class="page">
  <header><h1>Why two castes</h1><p class="muted">Four results of the paper with their parameters free to move. The curves are computed here from the formulas; the dots in the first chart are sampled on the server.</p></header>

  <section class="sheet"><h2>When does a hunter swarm shrink?</h2><div class="split"><div>
    <p>One mutation multiplies the spread of the swarm by κ. Here ρ is the spread of the elite marks relative to the raiders. Above the critical strength F<sub>c</sub> the swarm spreads, below it the swarm contracts.</p>
    <div class="eq">κ<sub>ρ</sub>(F) = (1 − F)<sup>2</sup> + (2 + ρ)F<sup>2</sup>,&ensp; F<sub>c</sub> = <span>2 / (3 + </span>ρ<span>)</span></div>
    ${slider("Elite spread ρ", "rho", 0, 1, .05, .2)}${slider("Raid strength F", "F", 0, 1, .01, .6)}
    <p id="t1"></p></div><div class="chart" id="contraction"></div></div></section>

  <section class="sheet"><h2>The success rate sets the strength</h2><div class="split"><div>
    <p>Hunters measure the share S of successful raids. Many successes give strong raids and a narrow choice of elite marks. Few successes give weak raids and a wide choice.</p>
    <div class="eq">μ<sub>F</sub> = 0.4 + 0.25 <span>tanh</span>(5S)<br>elite share = 0.7 e<sup>−7S</sup></div>
    ${slider("Success rate S", "S", 0, 1, .01, .15)}${slider("Elite spread ρ", "rho2", 0, 1, .05, .2)}
    <p id="t2"></p></div><div class="chart" id="success"></div></div></section>

  <section class="sheet"><h2>A wide heat ball sees through the ripples</h2><div class="split"><div>
    <p>Bees rank points drawn from a Gaussian, so they follow the smoothed landscape. On a Rastrigin function with ripple height A, the false minima vanish above a critical width σ*.</p>
    <div class="eq">f<sub>σ</sub>(m) = σ<sup>2</sup> + m<sup>2</sup> − A e<sup>−2π²σ²</sup> <span>cos</span>(2πm)</div>
    ${slider("Ball width σ", "sig", 0, 1, .01, .3)}${slider("Ripple height A", "A", 1, 30, 1, 10)}
    <p id="t3"></p></div><div class="chart" id="smooth"></div></div></section>

  <section class="sheet"><h2>What an even split costs at worst</h2><div class="split"><div>
    <p>If both castes run side by side and the bees hold the share s, the target is reached after τ<sub>s</sub> evaluations. The worst ratio to the faster caste is smallest at one half, where it is two. AGHOA-II avoids this cost: the bees start only when the hunters have collapsed.</p>
    <div class="eq">τ<sub>s</sub> = <span>min</span>{ τ<sub>H</sub> / (1 − s), τ<sub>B</sub> / s }</div>
    ${slider("Share of the bees s", "s", .05, .95, .01, .5)}${slider("Hunters alone need τ<sub>H</sub>", "tH", 5, 100, 1, 80)}${slider("Bees alone need τ<sub>B</sub>", "tB", 5, 100, 1, 30)}
    <p id="t4"></p></div><div class="chart" id="share"></div></div></section></div>`));
  const v = k => +$("#" + k, root).value, put = (k, h) => ($("#" + k, root).innerHTML = h), node = k => $("#" + k, root);
  const L = (c, w = 2.4, dash = "solid") => ({ color: css(c), width: w, dash });
  const range = (a, b, n = 201) => Array.from({ length: n }, (_, i) => a + (b - a) * i / (n - 1));
  const line = (x, y0, y1, c = "--ink", dash = "dash") => ({ type: "line", x0: x, x1: x, y0, y1, line: L(c, 1.6, dash) });
  const note = (x, y, text, o = {}) => ({ x, y, text, showarrow: false, bgcolor: css("--panel"), borderpad: 2, font: { size: 13, color: css("--ink") }, ...o });
  const dot = (x, y, c) => ({ x: [x], y: [y], mode: "markers", type: "scatter", marker: { size: 13, color: css(c), line: { color: css("--panel"), width: 2 } }, hoverinfo: "skip" });

  let busy = false;
  async function sample() {
    const rho = v("rho");
    if (busy || measured.rho === rho) return;
    busy = true;
    try { measured = { rho, points: (await api("theory/contraction", { rho })).points }; } catch { measured = { rho, points: null }; }
    busy = false;
    if (root.contains(node("contraction"))) { contraction(); sample(); }
  }
  function contraction() {
    const r = v("rho"), F = v("F"), k = f => (1 - f) ** 2 + (2 + r) * f * f, fc = 2 / (3 + r), x = range(0, 1);
    const T = [{ x, y: x.map(k), mode: "lines", type: "scatter", line: L("--mark", 3), hovertemplate: "F %{x:.2f}<br>predicted %{y:.3f}<extra></extra>" }];
    if (measured.rho === r && measured.points) T.push({ x: measured.points.map(p => p[0]), y: measured.points.map(p => p[1]), error_y: { type: "data", array: measured.points.map(p => p[2]), color: css("--raider"), thickness: 1.3, width: 3 }, mode: "markers", type: "scatter", marker: { color: css("--raider"), size: 7 }, hovertemplate: "F %{x:.2f}<br>sampled %{y:.3f}<extra></extra>" });
    T.push(dot(F, k(F), "--ink"));
    draw(node("contraction"), T, { xaxis: axis("Raid strength F", { range: [0, 1] }), yaxis: axis("Spread after one mutation κ", { range: [0, 3.1] }), shapes: [{ type: "line", x0: 0, x1: 1, y0: 1, y1: 1, line: L("--muted", 1.2) }, line(fc, 0, 3.1)],
      annotations: [note(fc, 2.95, `F<sub>c</sub> = ${fc.toFixed(3)}`, { xanchor: "right", xshift: -7 }), note(.02, 2.7, "Line: formula. Dots: 12 samples of 200 raiders in 10 dimensions, mean and SD.", { xanchor: "left", font: { size: 12.5, color: css("--muted") } })] });
    put("t1", `At F = ${F.toFixed(2)} the spread is multiplied by <b>${k(F).toFixed(3)}</b>, so without selection the swarm <b>${Math.abs(k(F) - 1) < .004 ? "keeps its size" : k(F) > 1 ? "spreads" : "shrinks"}</b>.`);
  }
  function success() {
    const S = v("S"), r = v("rho2"), mu = s => .4 + .25 * Math.tanh(5 * s), e = s => .7 * Math.exp(-7 * s), fc = 2 / (3 + r), x = range(0, 1), sc = fc < .65 && fc > .4 ? Math.atanh((fc - .4) / .25) / 5 : null;
    draw(node("success"), [{ x, y: x.map(mu), mode: "lines", type: "scatter", line: L("--raider", 3), hovertemplate: "S %{x:.2f}<br>mean F %{y:.3f}<extra></extra>" }, { x, y: x.map(e), mode: "lines", type: "scatter", line: L("--mark", 3, "dash"), hovertemplate: "S %{x:.2f}<br>elite share %{y:.3f}<extra></extra>" }, dot(S, mu(S), "--raider"), dot(S, e(S), "--mark")],
      { xaxis: axis("Success rate S", { range: [0, 1] }), yaxis: axis("Value", { range: [0, .82] }), shapes: [{ type: "line", x0: 0, x1: 1, y0: fc, y1: fc, line: L("--ink", 1.4, "dash") }],
        annotations: [note(.99, Math.max(.65, fc), fc > .65 ? "critical strength F<sub>c</sub>" : "mean strength μ<sub>F</sub>", { xanchor: "right", yanchor: "bottom", yshift: 6 }), note(.99, Math.min(.65, fc), fc > .65 ? "mean strength μ<sub>F</sub>" : "critical strength F<sub>c</sub>", { xanchor: "right", yanchor: "top", yshift: -6 }), note(.42, e(.42), "elite share", { xanchor: "left", yshift: 16 })] });
    put("t2", `At S = ${pct(S)} the mean strength is <b>${mu(S).toFixed(3)}</b> and raids copy marks from the best <b>${pct(e(S))}</b>. ` + (sc !== null ? `The strength passes F<sub>c</sub> at S = ${pct(sc, 1)}.` : "The strength stays below F<sub>c</sub> at every success rate."));
  }
  function smooth() {
    const s = v("sig"), A = v("A"), g = A * Math.exp(-2 * Math.PI ** 2 * s * s), x = range(-3, 3, 401), f = (m, a, q) => q * q + m * m - a * Math.cos(2 * Math.PI * m);
    const st = Math.sqrt(Math.max(0, Math.log(2 * Math.PI ** 2 * CHI * A)) / (2 * Math.PI ** 2)), y = x.map(m => f(m, g, s));
    let k = 0; for (let i = 1; i < y.length - 1; i++) if (y[i] < y[i - 1] && y[i] <= y[i + 1]) k++;
    draw(node("smooth"), [{ x, y: x.map(m => f(m, A, 0)), mode: "lines", type: "scatter", line: L("--g2", 1.8), hovertemplate: "m %{x:.2f}<br>original %{y:.2f}<extra></extra>" }, { x, y, mode: "lines", type: "scatter", line: L("--bee", 3.4), hovertemplate: "m %{x:.2f}<br>smoothed %{y:.2f}<extra></extra>" }],
      { xaxis: axis("Center of the ball m", { range: [-3, 3] }), yaxis: axis("Value", { range: [-A * 1.12, 9 + A * 1.3] }), annotations: [note(-2.95, 9 + A * 1.2, "Grey: original. Amber: as the ball sees it.", { xanchor: "left", font: { size: 12.5, color: css("--muted") } })] });
    put("t3", `σ* = ${st.toFixed(3)} for A = ${A}. At σ = ${s.toFixed(2)} the smoothed landscape has <b>${k === 1 ? "one minimum" : k + " minima"}</b> in this window.`);
  }
  function share() {
    const s = v("s"), H = v("tH"), B = v("tB"), T = q => Math.min(H / (1 - q), B / q), x = range(.05, .95, 181), top = Math.min(300, 1.15 * Math.max(...x.map(T))), m = Math.min(H, B);
    draw(node("share"), [{ x, y: x.map(q => H / (1 - q)), mode: "lines", type: "scatter", line: L("--raider", 1.6, "dash"), hoverinfo: "skip" }, { x, y: x.map(q => B / q), mode: "lines", type: "scatter", line: L("--bee", 1.6, "dash"), hoverinfo: "skip" },
      { x, y: x.map(T), mode: "lines", type: "scatter", line: L("--ink", 3), hovertemplate: "s %{x:.2f}<br>τ %{y:.1f}<extra></extra>" }, dot(s, T(s), "--accent")],
      { xaxis: axis("Share of the bees s", { range: [0, 1] }), yaxis: axis("Evaluations, thousands", { range: [0, top] }), shapes: [{ type: "line", x0: 0, x1: 1, y0: m, y1: m, line: L("--muted", 1.2) }],
        annotations: [note(.01, m, "faster caste alone", { xanchor: "left", yshift: -11, font: { size: 12.5, color: css("--muted") } }), note(.99, top * .95, "Red: hunters. Amber: bees. Thick: whichever arrives first.", { xanchor: "right", font: { size: 12.5, color: css("--muted") } })] });
    put("t4", `Side by side they need <b>${T(s).toFixed(0)} thousand</b> evaluations, ${(T(s) / m).toFixed(2)} times the faster caste alone. With s = ${s.toFixed(2)} the ratio can never exceed <b>${Math.max(1 / s, 1 / (1 - s)).toFixed(2)}</b>.`);
  }
  const two = x => x.toFixed(2);
  bindSlider(root, "rho", two, () => { contraction(); sample(); }); bindSlider(root, "F", two, contraction);
  bindSlider(root, "S", x => pct(x), success); bindSlider(root, "rho2", two, success);
  bindSlider(root, "sig", two, smooth); bindSlider(root, "A", String, smooth);
  bindSlider(root, "s", two, share); bindSlider(root, "tH", x => x + " thousand", share); bindSlider(root, "tB", x => x + " thousand", share);
  const all = () => { contraction(); success(); smooth(); share(); };
  all(); sample();
  return { theme: all };
}
