// WebGL2 relief map of the objective with both castes on it.
import { css, floats, fmt } from "./util.js";

const rgb = h => { const n = parseInt(h.slice(1), 16); return [(n >> 16) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
const HZ = 0.5;

const TERRAIN_V = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in float m; uniform mat4 M; uniform float flat_; out float h; out float box; out vec3 N; out vec2 q;
void main(){h=p.z/${HZ.toFixed(3)};box=m;N=n;q=p.xy;gl_Position=M*vec4(p.xy,p.z*(1.-flat_),1.);}`;
const TERRAIN_F = `#version 300 es
precision highp float; in float h; in float box; in vec3 N; in vec2 q; uniform vec3 lo,mi,hi,ink,paper; uniform float flat_,skirt; out vec4 o;
void main(){
  if(skirt>.5){o=vec4(mix(paper,mix(lo,ink,.35),.35+.65*box),1.);return;}
  float t=clamp(h,0.,1.); vec3 c=t<.5?mix(lo,mi,t*2.):mix(mi,hi,t*2.-1.);
  vec3 n=normalize(N); float l=dot(n,normalize(vec3(-.5,.55,.75))); c*=mix(.66+.42*l,1.,flat_*.6);
  float k=h*16., w=max(fwidth(k),1e-5), d=abs(fract(k-.5)-.5)/w, big=step(abs(mod(floor(k+.5),4.)),.5);
  float line=(1.-smoothstep(.3+.35*big,1.1+.5*big,d))*(1.-smoothstep(.35,.9,w));
  c=mix(c,ink,line*(.26+.3*big)); o=vec4(mix(paper,c,.3+.7*smoothstep(.4,.6,box)),1.);
}`;
const POINT_V = `#version 300 es
layout(location=0) in vec3 p; uniform mat4 M; uniform float size,flat_; void main(){gl_Position=M*vec4(p.xy,(p.z+.012)*(1.-flat_)+.004*flat_,1.); gl_PointSize=size*clamp(3./gl_Position.w,.6,2.2);}`;
const POINT_F = `#version 300 es
precision highp float; uniform vec3 col,edge; uniform float alpha,shape; out vec4 o;
void main(){vec2 u=gl_PointCoord*2.-1.; float r=length(u), a, e;
  if(shape<.5){a=1.-smoothstep(.86,1.,r); e=smoothstep(.6,.72,r);}
  else if(shape<1.5){a=(1.-smoothstep(.88,1.,r))*smoothstep(.42,.54,r); e=0.;}
  else {vec2 v=abs(u); float d=max(v.x*.866+v.y*.5,v.y); a=1.-smoothstep(.78,.9,d); e=smoothstep(.54,.64,d);}
  if(a*alpha<.01)discard; o=vec4(mix(col,edge,e*.85),a*alpha);}`;
const LINE_V = `#version 300 es
layout(location=0) in vec3 a; layout(location=1) in vec3 b; layout(location=2) in vec2 s; uniform mat4 M; uniform vec2 px; uniform float w,flat_;
vec4 f(vec3 p){return M*vec4(p.xy,(p.z+.008)*(1.-flat_)+.003*flat_,1.);}
void main(){vec4 A=f(a),B=f(b),P=s.x<.5?A:B; vec2 d=(B.xy/B.w-A.xy/A.w)*px; d=length(d)<1e-6?vec2(1,0):normalize(d); P.xy+=vec2(-d.y,d.x)*s.y*w/px*P.w; gl_Position=P;}`;
const LINE_F = `#version 300 es
precision highp float; uniform vec4 col; out vec4 o; void main(){o=col;}`;

const mul = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); };

export class Scene {
  constructor(canvas, box) {
    this.c = canvas; this.box = box;
    const g = this.g = canvas.getContext("webgl2", { antialias: true, alpha: false, preserveDrawingBuffer: true });
    if (!g) throw new Error("This browser has WebGL 2 switched off. Turn on hardware acceleration to see the 3D view.");
    this.P = { t: this.prog(TERRAIN_V, TERRAIN_F), p: this.prog(POINT_V, POINT_F), l: this.prog(LINE_V, LINE_F) };
    this.tv = g.createVertexArray(); this.tb = g.createBuffer(); this.ti = g.createBuffer();
    this.sv = g.createVertexArray(); this.sb = g.createBuffer();
    this.pv = g.createVertexArray(); this.pb = g.createBuffer();
    this.lv = g.createVertexArray(); this.lb = g.createBuffer();
    this.home();
    this.flat = 0; this.flatTo = 0; this.t = 0; this.show = { marks: true, trail: true };
    this.tags = {};
    this.input();
    this.ro = new ResizeObserver(() => this.dirty()); this.ro.observe(canvas);
    this.theme();
  }
  home() { this.yaw = -0.6; this.pitch = 0.72; this.dist = 4.15; this.tx = 0; this.ty = 0; }
  destroy() { this.ro.disconnect(); cancelAnimationFrame(this.raf); this.dead = true; this.g.getExtension("WEBGL_lose_context")?.loseContext(); }
  prog(v, f) {
    const g = this.g, p = g.createProgram();
    for (const [t, s] of [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]]) {
      const h = g.createShader(t); g.shaderSource(h, s); g.compileShader(h);
      if (!g.getShaderParameter(h, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(h));
      g.attachShader(p, h);
    }
    g.linkProgram(p);
    const u = {}, n = g.getProgramParameter(p, g.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const a = g.getActiveUniform(p, i).name; u[a] = g.getUniformLocation(p, a); }
    return { p, u };
  }
  theme() {
    this.col = Object.fromEntries(["low", "mid", "high", "contour", "paper", "panel", "ink", "raider", "mark", "bee", "bee-fill"].map(k => [k, rgb(css("--" + k))]));
    this.dirty();
  }
  dirty() { if (!this.raf && !this.dead) this.raf = requestAnimationFrame(() => { this.raf = 0; this.render(); }); }

  setRun(run) {
    this.run = run;
    const { n, x, y } = run.surface, z = floats(run.surface.z), g = this.g;
    this.n = n; this.ax = x; this.ay = y; this.points = floats(run.points);
    let lo = run.best, hi = -Infinity;
    for (const v of z) if (isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; }
    const u = Float64Array.from(z).filter(isFinite).map(v => (v - lo) / (hi - lo || 1)).sort(), m = u[u.length >> 1];
    let k = 0;
    if (m < 0.22) { let a = -3, b = 40; for (let i = 0; i < 60; i++) { const c = (a + b) / 2, e = Math.exp(c); Math.asinh(e * m) / Math.asinh(e) < 0.33 ? a = c : b = c; } k = Math.exp(a); }
    this.h = v => { const q = Math.min(1.25, Math.max(0, (v - lo) / (hi - lo || 1))); return HZ * (k ? Math.asinh(k * q) / Math.asinh(k) : q); };
    this.stretched = k > 0;
    const V = new Float32Array(n * n * 7), I0 = run.surface.inside ? floats(run.surface.inside) : null, H = this.H = new Float32Array(n * n), s = 2 / (n - 1);
    for (let i = 0; i < n * n; i++) H[i] = isFinite(z[i]) ? this.h(z[i]) : NaN;
    const at = (i, j) => H[Math.min(n - 1, Math.max(0, j)) * n + Math.min(n - 1, Math.max(0, i))];
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const o = (j * n + i) * 7, c = at(i, j), f = v => isFinite(v) ? v : c;
      const N = unit([-(f(at(i + 1, j)) - f(at(i - 1, j))) / (2 * s), -(f(at(i, j + 1)) - f(at(i, j - 1))) / (2 * s), 1]);
      V.set([-1 + i * s, -1 + j * s, isFinite(c) ? c : 0, ...N, I0 ? I0[j * n + i] : 1], o);
    }
    const I = [];
    for (let j = 0; j < n - 1; j++) for (let i = 0; i < n - 1; i++) {
      const a = j * n + i;
      if (isFinite(H[a] + H[a + 1] + H[a + n] + H[a + n + 1])) I.push(a, a + 1, a + n, a + 1, a + n + 1, a + n);
    }
    this.ni = I.length;
    g.bindVertexArray(this.tv);
    g.bindBuffer(g.ARRAY_BUFFER, this.tb); g.bufferData(g.ARRAY_BUFFER, V, g.STATIC_DRAW);
    g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, this.ti); g.bufferData(g.ELEMENT_ARRAY_BUFFER, new Uint32Array(I), g.STATIC_DRAW);
    this.attr(0, 3, 28, 0); this.attr(1, 3, 28, 12); this.attr(2, 1, 28, 24);
    // cut sides of the relief block
    const S = [], base = -0.1, side = (i0, j0, i1, j1) => {
      const a = at(i0, j0), b = at(i1, j1); if (!isFinite(a + b)) return;
      const A = [-1 + i0 * s, -1 + j0 * s], B = [-1 + i1 * s, -1 + j1 * s], q = [0, 0, 1, I0 ? Math.min(I0[j0 * n + i0], I0[j1 * n + i1]) : 1];
      S.push(...A, a, ...q, ...B, b, ...q, ...A, base, ...q, ...B, b, ...q, ...B, base, ...q, ...A, base, ...q);
    };
    for (let i = 0; i < n - 1; i++) { side(i, 0, i + 1, 0); side(i, n - 1, i + 1, n - 1); side(0, i, 0, i + 1); side(n - 1, i, n - 1, i + 1); }
    this.ns = S.length / 7;
    g.bindVertexArray(this.sv); g.bindBuffer(g.ARRAY_BUFFER, this.sb); g.bufferData(g.ARRAY_BUFFER, new Float32Array(S), g.STATIC_DRAW);
    this.attr(0, 3, 28, 0); this.attr(1, 3, 28, 12); this.attr(2, 1, 28, 24);
    g.bindVertexArray(this.pv); g.bindBuffer(g.ARRAY_BUFFER, this.pb);
    const Q = new Float32Array(this.points.length);
    for (let i = 0; i < Q.length; i += 3) { Q[i] = this.X(this.points[i]); Q[i + 1] = this.Y(this.points[i + 1]); Q[i + 2] = this.h(this.points[i + 2]); }
    g.bufferData(g.ARRAY_BUFFER, Q, g.STATIC_DRAW); this.attr(0, 3, 12, 0);
    g.bindVertexArray(this.lv); g.bindBuffer(g.ARRAY_BUFFER, this.lb); this.attr(0, 3, 32, 0); this.attr(1, 3, 32, 12); this.attr(2, 2, 32, 24);
    g.bindVertexArray(null);
    this.dirty();
  }
  attr(i, k, stride, off) { const g = this.g; g.enableVertexAttribArray(i); g.vertexAttribPointer(i, k, g.FLOAT, false, stride, off); }
  X(v) { return 2 * (v - this.ax[0]) / (this.ax[1] - this.ax[0]) - 1; }
  Y(v) { return 2 * (v - this.ay[0]) / (this.ay[1] - this.ay[0]) - 1; }
  ground(x, y) {
    const n = this.n, a = (x + 1) / 2 * (n - 1), b = (y + 1) / 2 * (n - 1);
    if (a < 0 || b < 0 || a > n - 1 || b > n - 1) return NaN;
    const i = Math.min(n - 2, a | 0), j = Math.min(n - 2, b | 0), u = a - i, v = b - j, H = this.H, o = j * n + i;
    return (H[o] * (1 - u) + H[o + 1] * u) * (1 - v) + (H[o + n] * (1 - u) + H[o + n + 1] * u) * v;
  }
  /** t: frame position, may be fractional */
  setTime(t) { this.t = t; this.dirty(); }

  render() {
    const g = this.g, r = this.c.getBoundingClientRect(), k = Math.min(devicePixelRatio || 1, 2), W = Math.max(1, Math.round(r.width * k)), H = Math.max(1, Math.round(r.height * k));
    if (this.c.width !== W || this.c.height !== H) { this.c.width = W; this.c.height = H; }
    const C = this.col;
    g.viewport(0, 0, W, H); g.clearColor(...C.paper, 1); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT);
    if (!this.run) return;
    if (Math.abs(this.flat - this.flatTo) > .002) { this.flat += (this.flatTo - this.flat) * .18; this.dirty(); } else this.flat = this.flatTo;
    const f = this.flat, pitch = this.pitch * (1 - f) + 1.5707 * f, yaw = this.yaw * (1 - f), asp = W / H, zoom = this.dist * Math.max(1, 1.28 / asp);
    const tgt = [this.tx, this.ty, -.08 * (1 - f)], dir = [Math.sin(yaw) * Math.cos(pitch), -Math.cos(yaw) * Math.cos(pitch), Math.sin(pitch)], eye = tgt.map((v, i) => v + dir[i] * zoom);
    const fw = unit(sub(tgt, eye)), right = [Math.cos(yaw), Math.sin(yaw), 0], upv = cross(right, fw);
    const V = new Float32Array([right[0], upv[0], -fw[0], 0, right[1], upv[1], -fw[1], 0, right[2], upv[2], -fw[2], 0, -dot(right, eye), -dot(upv, eye), dot(fw, eye), 1]);
    const q = 1 / Math.tan(.36), n = .1, far = 30, M = this.M = mul(new Float32Array([q / asp, 0, 0, 0, 0, q, 0, 0, 0, 0, (far + n) / (n - far), -1, 0, 0, 2 * far * n / (n - far), 0]), V);
    this.right = right; this.upv = upv; this.zoom = zoom;
    g.enable(g.DEPTH_TEST); g.disable(g.BLEND); g.depthFunc(g.LEQUAL);
    let p = this.P.t;
    g.useProgram(p.p); g.uniformMatrix4fv(p.u.M, false, M); g.uniform1f(p.u.flat_, f);
    g.uniform3fv(p.u.lo, C.low); g.uniform3fv(p.u.mi, C.mid); g.uniform3fv(p.u.hi, C.high); g.uniform3fv(p.u.ink, C.contour); g.uniform3fv(p.u.paper, C.paper);
    g.enable(g.POLYGON_OFFSET_FILL); g.polygonOffset(1.5, 2);
    g.uniform1f(p.u.skirt, 0); g.bindVertexArray(this.tv); g.drawElements(g.TRIANGLES, this.ni, g.UNSIGNED_INT, 0);
    if (f < .98 && this.ns) { g.uniform1f(p.u.skirt, 1); g.bindVertexArray(this.sv); g.drawArrays(g.TRIANGLES, 0, this.ns); }
    g.disable(g.POLYGON_OFFSET_FILL);
    g.enable(g.BLEND); g.blendFunc(g.SRC_ALPHA, g.ONE_MINUS_SRC_ALPHA); g.depthMask(false);

    const F = this.run.frames, i = Math.min(F.length - 1, Math.floor(this.t)), u = this.t - i, fr = F[i], nx = F[Math.min(F.length - 1, i + 1)];
    const lines = [];
    if (fr.g) {
      const same = nx.g && u > 0, e = same ? fr.g.map((v, j) => v + (nx.g[j] - v) * u) : fr.g;
      for (const s of [2, 1]) lines.push([this.ellipse(e, s), C["bee-fill"], s === 1 ? 3.2 : 2, s === 1 ? 1 : .75]);
      lines.push([this.ellipse(e, 1), C.ink, .9, .9]);
    }
    const best = [0, 1, 2].map(j => fr.best[j] + (nx.best[j] - fr.best[j]) * (u < .5 ? 0 : (u - .5) * 2)), bx = this.X(best[0]), by = this.Y(best[1]), bz = this.h(best[2]);
    lines.push([[[bx, by, bz, bx, by, bz + .3]], C.ink, 2, 1]);
    if (this.run.optimum) {
      const [ox, oy] = this.run.optimum, X = this.X(ox), Y = this.Y(oy), z = this.ground(X, Y), s = .045;
      if (isFinite(z)) lines.push([[[X - s, Y - s, z, X + s, Y + s, z], [X - s, Y + s, z, X + s, Y - s, z]], C.ink, 2, .9]);
    }
    const dots = (key, frame, col, edge, size, shape, a) => {
      const s = F[frame]?.[key]; if (!s) return;
      p = this.P.p; g.useProgram(p.p); g.uniformMatrix4fv(p.u.M, false, M); g.uniform1f(p.u.flat_, f); g.bindVertexArray(this.pv);
      g.uniform3fv(p.u.col, col); g.uniform3fv(p.u.edge, edge); g.uniform1f(p.u.size, size * k); g.uniform1f(p.u.shape, shape);
      g.depthFunc(g.GREATER); g.uniform1f(p.u.alpha, a * .16); g.drawArrays(g.POINTS, s[0], s[1]);
      g.depthFunc(g.LEQUAL); g.uniform1f(p.u.alpha, a); g.drawArrays(g.POINTS, s[0], s[1]);
    };
    const T = this.show.trail ? 3 : 0;
    for (let b = T; b >= 0; b--) {
      const j = i - b; if (j < 0) continue;
      const a = b ? .34 * (1 - (b - 1 + u) / T) : 1; if (a <= 0) continue;
      if (this.show.marks) dots("m", j, C.mark, C.mark, b ? 9 : 14, 1, b ? a * .8 : .9);
      dots("r", j, C.raider, b ? C.raider : C.ink, b ? 5 : 9.5, 0, a);
      dots("b", j, C["bee-fill"], b ? C["bee-fill"] : C.ink, b ? 6 : 11, 2, a);
    }
    p = this.P.l; g.useProgram(p.p); g.uniformMatrix4fv(p.u.M, false, M); g.uniform1f(p.u.flat_, f); g.uniform2f(p.u.px, W / 2, H / 2); g.bindVertexArray(this.lv); g.bindBuffer(g.ARRAY_BUFFER, this.lb);
    for (const [S, col, w, a] of lines) {
      const D = [];
      for (const s of S) { const A = s.slice(0, 3), B = s.slice(3); for (const [e, y] of [[0, -1], [0, 1], [1, -1], [0, 1], [1, 1], [1, -1]]) D.push(...A, ...B, e, y); }
      if (!D.length) continue;
      g.bufferData(g.ARRAY_BUFFER, new Float32Array(D), g.DYNAMIC_DRAW); g.uniform1f(p.u.w, w * k / 2);
      g.depthFunc(g.GREATER); g.uniform4f(p.u.col, ...col, a * .3); g.drawArrays(g.TRIANGLES, 0, D.length / 8);
      g.depthFunc(g.LEQUAL); g.uniform4f(p.u.col, ...col, a); g.drawArrays(g.TRIANGLES, 0, D.length / 8);
    }
    g.depthMask(true); g.bindVertexArray(null);
    this.tag("best", [bx, by, bz + .3], fmt(best[2]), "best");
    const d2 = this.run.d === 2, z0 = -.1, L = d2 ? ["x\u2081", "x\u2082"] : ["component 1", "component 2"], o = 1.1;
    const sy = f > .5 || Math.cos(yaw) >= 0 ? -1 : 1, sx = f > .5 ? -1 : Math.sin(yaw) >= 0 ? 1 : -1;   // the edges that face the viewer
    this.tag("x0", [-.96, sy * o, z0], fmt(this.ax[0], 2)); this.tag("x1", [.96, sy * o, z0], fmt(this.ax[1], 2)); this.tag("xl", [0, sy * (o + .03), z0], L[0]);
    this.tag("y0", [sx * (o + .02), -.96, z0], fmt(this.ay[0], 2)); this.tag("y1", [sx * (o + .02), .96, z0], fmt(this.ay[1], 2)); this.tag("yl", [sx * (o + .05), 0, z0], L[1]);
  }
  ellipse([mx, my, a, b, c], s) {
    // principal axes of the 2x2 covariance
    const t = (a + c) / 2, d = Math.hypot((a - c) / 2, b), l1 = Math.sqrt(Math.max(0, t + d)), l2 = Math.sqrt(Math.max(0, t - d)), th = .5 * Math.atan2(2 * b, a - c), ct = Math.cos(th), st = Math.sin(th), out = [];
    let P = null;
    for (let i = 0; i <= 96; i++) {
      const w = i / 96 * 2 * Math.PI, e = s * l1 * Math.cos(w), f = s * l2 * Math.sin(w), x = this.X(mx + ct * e - st * f), y = this.Y(my + st * e + ct * f), z = this.ground(x, y), Q = isFinite(z) ? [x, y, z] : null;
      if (P && Q) out.push([...P, ...Q]);
      P = Q;
    }
    return out;
  }
  tag(id, p, text, cls = "") {
    let t = this.tags[id];
    if (!t) { t = this.tags[id] = document.createElement("span"); t.className = "tag num " + cls; this.box.append(t); }
    const M = this.M, z = p[2] * (1 - this.flat), w = M[3] * p[0] + M[7] * p[1] + M[11] * z + M[15];
    const x = (M[0] * p[0] + M[4] * p[1] + M[8] * z + M[12]) / w, y = (M[1] * p[0] + M[5] * p[1] + M[9] * z + M[13]) / w;
    const off = Math.abs(x) > 1.02 || Math.abs(y) > 1.02 || w < 0;
    t.style.display = off ? "none" : "";
    t.style.left = (x + 1) * 50 + "%"; t.style.top = (1 - y) * 50 + "%";
    if (t.textContent !== text) t.textContent = text;
  }
  input() {
    const c = this.c, P = new Map();
    let gap = 0;
    c.addEventListener("pointerdown", e => { c.setPointerCapture(e.pointerId); P.set(e.pointerId, [e.clientX, e.clientY]); });
    const end = e => { P.delete(e.pointerId); gap = 0; };
    c.addEventListener("pointerup", end); c.addEventListener("pointercancel", end);
    c.addEventListener("pointermove", e => {
      const q = P.get(e.pointerId); if (!q) return;
      const dx = e.clientX - q[0], dy = e.clientY - q[1];
      P.set(e.pointerId, [e.clientX, e.clientY]);
      if (P.size === 2) {
        const [a, b] = [...P.values()], g = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (gap) this.zoomBy(gap / g); gap = g;
      } else if (e.shiftKey || e.buttons === 2 || this.flatTo) {
        const s = this.zoom * .72 / c.clientHeight;
        for (const [i, k] of [[0, "tx"], [1, "ty"]]) this[k] = Math.max(-1.2, Math.min(1.2, this[k] - dx * s * this.right[i] + dy * s * (this.upv[i] || 0)));
      } else { this.yaw -= dx * .006; this.pitch = Math.max(.08, Math.min(1.52, this.pitch + dy * .005)); }
      this.dirty();
    });
    c.addEventListener("contextmenu", e => e.preventDefault());
    c.addEventListener("wheel", e => { e.preventDefault(); this.zoomBy(Math.exp(e.deltaY * .0011)); }, { passive: false });
    c.addEventListener("dblclick", () => { this.home(); this.dirty(); });
  }
  zoomBy(f) { this.dist = Math.max(.25, Math.min(6, this.dist * f)); this.dirty(); }
}
