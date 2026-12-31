export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

export function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}
export const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

let hide;
export function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(hide);
  hide = setTimeout(() => (t.hidden = true), 6000);
}

export async function api(path, body, method) {
  let r;
  try {
    r = await fetch("/api/" + path, body || method ? {
      method: method || "POST", headers: { "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined
    } : undefined);
  } catch {
    throw new Error("The server does not answer. Start it again with: python run.py");
  }
  if (!r.ok) {
    let m = r.statusText;
    try {
      const d = (await r.json()).detail;
      m = typeof d === "string" ? d : d.map(e => `${e.loc.at(-1)}: ${e.msg}`).join(". ");
    } catch { /* keep the status text */ }
    throw new Error(m);
  }
  return r.json();
}

/** Starts a job and calls on[event](data) for its events. Returns a handle with stop(). */
export async function job(path, body, on) {
  const { job: id } = await api(path, body);
  const es = new EventSource(`/api/jobs/${id}/events`);
  const types = new Set([...Object.keys(on), "end"]);
  for (const t of types) es.addEventListener(t, e => {
    const d = JSON.parse(e.data);
    if (t === "end") es.close();
    on[t]?.(d);
  });
  es.onerror = () => { es.close(); on.end?.({ status: "failed", message: "The connection to the server was lost." }); };
  return { id, stop: () => api(`jobs/${id}`, null, "DELETE").catch(() => {}), close: () => es.close() };
}

export function floats(b64) {
  const s = atob(b64), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  return new Float32Array(a.buffer);
}

const sup = { "-": "\u207b", 0: "\u2070", 1: "\u00b9", 2: "\u00b2", 3: "\u00b3", 4: "\u2074", 5: "\u2075", 6: "\u2076", 7: "\u2077", 8: "\u2078", 9: "\u2079" };
export const pow10 = k => "10" + [...String(k)].map(c => sup[c]).join("");
export function fmt(v, p = 3) {
  if (v === null || v === undefined || !isFinite(v)) return "\u2013";
  if (v === 0) return "0";
  const a = Math.abs(v);
  if (a < 1e-3 || a >= 1e5) {
    let k = Math.floor(Math.log10(a)), m = v / 10 ** k;
    if (Math.abs(+m.toFixed(p - 2)) >= 10) { m /= 10; k++; }
    return `${m.toFixed(Math.max(0, p - 2)).replace("-", "\u2212")}\u00b7${pow10(k)}`;
  }
  return (+v.toPrecision(p)).toLocaleString("en-US", { maximumFractionDigits: 6 }).replace("-", "\u2212");
}
export const int = v => Math.round(v).toLocaleString("en-US");
export const pct = (v, d = 0) => (100 * v).toFixed(d) + "%";
export const pval = p => p === null || p === undefined ? "\u2013" : p < 0.001 ? "< 0.001" : p.toFixed(3);
export const median = a => { const b = [...a].sort((x, y) => x - y), n = b.length; return n % 2 ? b[(n - 1) / 2] : (b[n / 2 - 1] + b[n / 2]) / 2; };
export const quant = (b, q) => { const i = (b.length - 1) * q, k = Math.floor(i); return b[k] + (b[Math.min(k + 1, b.length - 1)] - b[k]) * (i - k); };
export function clock(s) { return s < 1 ? "under a second" : s < 90 ? `${Math.round(s)} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${(s / 3600).toFixed(1)} h`; }

/** Sets a 2D canvas to device pixels and returns [ctx, width, height] in CSS pixels. */
export function fit(c) {
  const r = c.getBoundingClientRect(), k = Math.min(devicePixelRatio || 1, 2.5), w = Math.max(1, r.width), h = Math.max(1, r.height);
  if (c.width !== Math.round(w * k) || c.height !== Math.round(h * k)) { c.width = Math.round(w * k); c.height = Math.round(h * k); }
  const g = c.getContext("2d");
  g.setTransform(k, 0, 0, k, 0, 0);
  g.clearRect(0, 0, w, h);
  return [g, w, h];
}

/** Segmented control. options: [[value, label], ...] */
export function seg(node, options, value, on) {
  node.classList.add("seg");
  node.innerHTML = options.map(([v, l]) => `<button type="button" data-v="${v}" aria-pressed="${v == value}">${l}</button>`).join("");
  node.value = String(value);
  node.set = v => { node.value = String(v); $$("button", node).forEach(b => b.setAttribute("aria-pressed", b.dataset.v == v)); };
  node.onclick = e => { const b = e.target.closest("button"); if (b && b.dataset.v !== node.value) { node.set(b.dataset.v); on(b.dataset.v); } };
  return node;
}

export function slider(label, id, min, max, step, value) {
  return `<label class="field"><span><span>${label}</span><output id="${id}-o">${value}</output></span><input type="range" id="${id}" min="${min}" max="${max}" step="${step}" value="${value}"></label>`;
}
export function bindSlider(root, id, show, on) {
  const i = $("#" + id, root), o = $(`#${id}-o`, root);
  const f = () => { o.textContent = show(+i.value); };
  f();
  i.oninput = () => { f(); on(+i.value); };
  return i;
}
export const meta = {};
