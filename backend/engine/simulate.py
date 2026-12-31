"""Instrumented runs: the same compiled steps as the benchmark, with a recording after every generation."""
import base64

import numpy as np

from . import problems as pr
from .batch import BatchRun
from .bees import ball_step, lam_def, new_ball
from .formula import compile_formula
from .hunters import collapsed, generation, init_hunters
from .optimizers import insert_mark
from .rng import make_rng, study_seed

MAX_FRAMES = 320
SHOW = 140


def b64(a, dtype=np.float32):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


def _tr(Z, w=None):
    if w is None:
        return float(Z.var(0).sum())
    w = w / w.sum()
    m = w @ Z
    return float((w @ (Z - m) ** 2).sum())


class Recorder:
    """Keeps every generation's scalars and a thinned set of population snapshots."""

    COLS = ("fe", "best", "phase", "N", "sr", "mF", "ne", "kpred", "kmeas", "rho", "cr", "lam", "sigma", "cond",
            "ball", "share")

    def __init__(self, d):
        self.d, self.rows, self.frames, self.stride, self.n = d, [], [], 1, 0
        self.ends = []

    def variance(self, Fr0, T0, o2, w, ne, F, V):
        sx = _tr(Fr0)
        if not sx > 0:
            return np.nan, np.nan, np.nan
        se, sa, st = _tr(T0[:ne]), _tr(Fr0[o2], w), _tr(T0)
        return ((1 - F) ** 2 * sx + F * F * (se + sa + st)) / sx, _tr(V) / sx, (se / st if st > 0 else np.nan)

    def row(self, **k):
        self.rows.append([float(k.get(c, np.nan)) for c in self.COLS])

    def frame(self, hunters=None, ball=None, xb=None, fb=None, force=False):
        i = len(self.rows) - 1
        self.n += 1
        if not force and self.n % self.stride:
            return
        fr = dict(i=i, xb=np.array(xb), fb=float(fb))
        if hunters is not None:
            Fr, FF, T, FT = hunters
            q = np.unique(np.linspace(0, len(FF) - 1, min(SHOW, len(FF))).astype(int))
            fr["r"] = (Fr[q].copy(), FF[q].copy())
            fr["m"] = (T[q].copy(), FT[q].copy())
        if ball is not None:
            m, S, X, f = ball
            q = np.unique(np.linspace(0, len(f) - 1, min(SHOW, len(f))).astype(int))
            fr["b"] = (X[q].copy(), f[q].copy())
            fr["g"] = (m.copy(), S.copy())
        self.frames.append(fr)
        if len(self.frames) > 2 * MAX_FRAMES:
            self.frames = self.frames[::2]
            self.stride *= 2


def _ball_view(P, A):
    X = np.clip(A.Xs, P.lo, P.hi)
    f = np.where(np.isfinite(A.Fs), A.Fs, np.nan)
    ok = np.isfinite(f)
    return A.m, A.c[0] ** 2 * A.C, X[ok], f[ok]


def _run_compiled(P, seed, method, o, rec):
    s, g = make_rng(seed)
    d, N0 = P.d, int(o["n0"] * P.d)
    state = dict(tau=None, ball=0)

    def hunt():
        N = H[5][0]
        o2 = np.argsort(H[1][:N], kind="stable")
        pre = (H[0][:N].copy(), H[2][:N].copy(), o2, np.exp(-3.0 * np.arange(N) / N))
        V = np.empty((N, d))
        generation(P, s, g, H, N0, P.st[1], V, True)
        n = H[5][0]
        kp, km, rho = rec.variance(*pre, H[5][4], H[6][1], V)
        return dict(fe=P.st[2], best=P.st[0], phase=0, N=n, sr=H[6][0], mF=H[6][1], ne=H[5][4], kpred=kp, kmeas=km,
                    rho=rho, cr=H[4].mean())

    def pop():
        n = H[5][0]
        return H[0][:n], H[1][:n], H[2][:n], H[3][:n]

    def bee(A):
        return dict(fe=P.st[2], best=P.st[0], phase=1, lam=A.lam, sigma=A.c[0] * A.D.max(), cond=(A.D.max() / A.D.min()) ** 2,
                    ball=state["ball"])

    if method != "ipop":
        H = init_hunters(P, s, o["n0"])
        rec.row(fe=P.st[2], best=P.st[0], phase=0, N=N0, share=0.0)
        rec.frame(pop(), None, P.xb, P.st[0], True)
    if method in ("aghoa2", "lsrtde"):
        while not pr.done(P):
            rec.row(**hunt())
            stop = method == "aghoa2" and collapsed(P, H, o["tolx"], o["tolf"])
            rec.frame(pop(), None, P.xb, P.st[0], stop or pr.done(P))
            if stop:
                state["tau"] = P.st[2]
                break
    if method in ("aghoa2", "ipop"):
        l0 = lam_def(d)
        lam = int(o["lam1"] * l0)
        while not pr.done(P):
            A = new_ball(P, s, lam)
            state["ball"] += 1
            go = True
            while go and not pr.done(P):
                go = ball_step(P, s, g, A)
                rec.row(**bee(A))
                rec.frame(None, _ball_view(P, A), P.xb, P.st[0], not go)
            rec.ends.append(dict(fe=P.st[2], lam=lam, gens=int(A.k[0]), best=float(P.st[0])))
            lam = max(l0, int(min(2 * lam, 10 * N0, (P.st[1] - P.st[2]) // max(1, A.k[0]))))
    if method == "aghoa2c":
        _concurrent(P, s, g, o, rec, H, N0, hunt, pop, bee, state)
    return state["tau"]


def _concurrent(P, s, g, o, rec, H, N0, hunt, pop, bee, state):
    d, l0 = P.d, lam_def(P.d)
    lam, A, retired, quota, zeta, share = int(o["lam1"] * l0), None, False, 0.0, 0.0, 0.5
    bf, bx, last = np.inf, None, None
    while not pr.done(P):
        g0, fe = P.st[0], P.st[2]
        row = hunt()
        g1 = P.st[0]
        if not retired and pr.prog(P) >= 0.1:
            quota += (P.st[2] - fe) * share / (1 - share)
            while quota >= lam and not pr.done(P) and not retired:
                if A is None:
                    A = new_ball(P, s, lam)
                    state["ball"] += 1
                    bf = np.inf
                fe = P.st[2]
                go = ball_step(P, s, g, A)
                quota -= P.st[2] - fe
                i = int(np.argmin(A.Fs))
                if A.Fs[i] < bf:
                    bf, bx = A.Fs[i], np.clip(A.Xs[i], P.lo, P.hi)
                last = _ball_view(P, A)
                row.update({k: v for k, v in bee(A).items() if k not in ("phase", "fe", "best")})
                if not go:
                    if bx is not None:
                        insert_mark(H, bx, bf)
                    n = min(2.0 * lam, 10.0 * N0, np.floor((P.st[1] - P.st[2]) * share / max(1, A.k[0])))
                    rec.ends.append(dict(fe=P.st[2], lam=lam, gens=int(A.k[0]), best=float(P.st[0])))
                    retired, lam, A = n < l0, int(max(n, l0)), None
                    if retired:
                        last = None
        zeta = 0.98 * zeta + 0.3 * (float(P.st[0] < g1) - float(g1 < g0))
        share = 0.2 + 0.6 / (1 + np.exp(-zeta))
        row.update(fe=P.st[2], best=P.st[0], phase=2, share=0.0 if retired else share)
        rec.row(**row)
        rec.frame(pop(), last, P.xb, P.st[0], pr.done(P))


def _run_batch(f, lo, hi, budget, seed, method, o, rec):
    def cb(run, kind, q):
        if kind == "hunters":
            Fr0, T0, o2, w, ne, mF, V = q["pre"]
            kp, km, rho = rec.variance(Fr0, T0, o2, w, ne, mF, V)
            rec.row(fe=run.fe, best=run.best, phase=0, N=q["N"], sr=q["SR"], mF=mF, ne=ne, kpred=kp, kmeas=km, rho=rho,
                    cr=q["MC"].mean())
            rec.frame((q["Fr"], q["FF"], q["T"], q["FT"]), None, run.xb, run.best)
        else:
            A = q["A"]
            rec.row(fe=run.fe, best=run.best, phase=1, lam=A.lam, sigma=A.c[0] * A.D.max(), cond=(A.D.max() / A.D.min()) ** 2,
                    ball=q["ball"])
            rec.frame(None, (A.m, A.c[0] ** 2 * A.C, q["X"], q["f"]), run.xb, run.best)
    run = BatchRun(f, lo, hi, budget, seed, o["n0"], o["lam1"], o["tolx"], o["tolf"], on_generation=cb)
    run.run(bees=method == "aghoa2")
    return run


def simulate(suite, fid, d, budget, method, seed, opts, formula=None, box=None, study_run=None):
    o = dict(n0=20.0, lam1=10.0, tolx=1e-10, tolf=1e-12)
    o.update({k: float(v) for k, v in (opts or {}).items() if v is not None})
    rec = Recorder(d)
    if formula:
        if method not in ("aghoa2", "lsrtde"):
            raise ValueError("A formula runs with AGHOA-II or with the hunters alone.")
        f = compile_formula(formula, d)
        lo, hi = np.full(d, box[0]), np.full(d, box[1])
        run = _run_batch(f, lo, hi, budget, seed, method, o, rec)
        xb, best, tau, fe, name, opt, many = run.xb, run.best, run.tau, run.fe, "Your formula", None, f
        log = None
    else:
        P = pr.make_problem(suite, fid, d, budget)
        if study_run is not None:
            seed = study_seed({"aghoa2": "aghoa2s", "aghoa2c": "aghoa2"}.get(method, method), suite, fid, d, study_run)
        tau = _run_compiled(P, seed, method, o, rec)
        xb, best, fe, name = P.xb.copy(), float(P.st[0]), int(P.st[2]), pr.title(suite, fid)
        lo, hi, opt = P.lo, P.hi, pr.optimum(suite, fid, d)
        many = lambda X: pr.raw_many(P, np.ascontiguousarray(X))
    return _pack(rec, d, lo, hi, many, xb, best, tau, fe, budget, name, opt, method, o)


def _pack(rec, d, lo, hi, many, xb, best, tau, fe, budget, name, opt, method, o):
    fr = rec.frames
    if len(fr) > MAX_FRAMES:
        keep = set(np.linspace(0, len(fr) - 1, MAX_FRAMES).astype(int))
        cut = next((i for i, f in enumerate(fr) if "b" in f and "r" not in f), None)
        keep |= {0, len(fr) - 1} | ({cut - 1, cut} if cut else set())
        fr = [f for i, f in enumerate(fr) if i in keep]
    # projection: identity in 2-D, principal plane of all recorded points otherwise
    if d == 2:
        c, B = np.zeros(2), np.eye(2)
        var = [1.0, 0.0]
    else:
        Z = np.vstack([f[k][0][::3] for f in fr for k in ("r", "b") if k in f])
        c = xb.copy()
        U, S, Vt = np.linalg.svd(Z - Z.mean(0), full_matrices=False)
        B = Vt[:2].T
        var = [float(S[0] ** 2 / (S ** 2).sum()), float(S[1] ** 2 / (S ** 2).sum())]
    pj = lambda X: (X - c) @ B
    if d == 2:
        a, b = (lo[0], hi[0]), (lo[1], hi[1])
    else:
        Q = np.vstack([pj(f[k][0]) for f in fr for k in ("r", "b") if k in f])
        r = 1.05 * np.abs(Q).max(0)
        a, b = (-r[0], r[0]), (-r[1], r[1])
    n = 161 if d == 2 else 121
    gx, gy = np.linspace(*a, n), np.linspace(*b, n)
    G = np.stack(np.meshgrid(gx, gy), -1).reshape(-1, 2) @ B.T + c
    inside = ((G >= lo - 1e-9) & (G <= hi + 1e-9)).all(1)
    surf = np.asarray(many(G if d > 2 else np.clip(G, lo, hi)), float)     # a slice can leave the box; the view dims that part
    pts, off, frames = [], 0, []
    for f in fr:
        e = {"i": f["i"], "best": [*map(float, pj(f["xb"][None])[0]), f["fb"]]}
        for k in ("r", "m", "b"):
            if k in f:
                X, v = f[k]
                if k == "b":
                    v = many(X)            # the ball ranks with a boundary penalty; show the plain value
                pts.append(np.column_stack([pj(X), v]))
                e[k] = [off, len(v)]
                off += len(v)
        if "g" in f:
            m, S = f["g"]
            S2 = B.T @ S @ B
            e["g"] = [*map(float, pj(m[None])[0]), float(S2[0, 0]), float(S2[0, 1]), float(S2[1, 1])]
        frames.append(e)
    R = np.array(rec.rows)
    ix = np.arange(len(R))
    if len(R) > 1600:
        ix = np.unique(np.r_[np.linspace(0, len(R) - 1, 1600).astype(int), [f["i"] for f in fr]])
    pos = {int(v): k for k, v in enumerate(ix)}
    for e in frames:
        e["i"] = pos[e["i"]]
    R = R[ix]
    clean = lambda v: [None if not np.isfinite(q) else float(q) for q in v]
    ok = opt is not None
    return dict(
        name=name, d=d, budget=int(budget), fe=int(fe), method=method, best=float(best), xbest=[float(v) for v in xb],
        tau=None if tau is None else float(tau), balls=rec.ends, options=o,
        rows={k: clean(R[:, j]) for j, k in enumerate(rec.COLS)}, frames=frames,
        points=b64(np.vstack(pts)), surface=dict(n=n, x=[float(a[0]), float(a[1])], y=[float(b[0]), float(b[1])], z=b64(surf), inside=None if inside.all() else b64(inside)),
        optimum=[float(v) for v in pj(opt[None])[0]] if ok and d == 2 else None, plane=var,
        generations=len(rec.rows))
