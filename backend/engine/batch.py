"""AGHOA-II for objectives that live outside compiled code (formulas, neural networks, your own functions).

The objective receives a whole generation, an array of shape (n, d), and returns n values. The only
difference from the compiled engine is that a raid sees the raiders as they were at the start of the
generation, because all raids of a generation are evaluated together.
"""
import numpy as np

from .bees import ball_sample, ball_tell, lam_def, new_ball
from .problems import Problem
from .rng import make_rng


class Stop(Exception):
    pass


class BatchRun:
    """Runs AGHOA-II on `func`. `on_generation(self, kind, info)` is called after every generation."""

    def __init__(self, func, lo, hi, budget, seed=0, n0=20.0, lam1=10.0, tolx=1e-10, tolf=1e-12, x0=None,
                 on_generation=None):
        self.func, self.budget = func, int(budget)
        self.lo = np.asarray(lo, float)
        self.hi = np.asarray(hi, float)
        self.d = len(self.lo)
        self.rng = np.random.default_rng(seed)
        self.s, self.g = make_rng(seed)
        self.n0, self.lam1, self.tolx, self.tolf, self.x0 = n0, lam1, tolx, tolf, x0
        self.cb = on_generation
        self.fe = 0
        self.best = np.inf
        self.xb = np.zeros(self.d)
        self.tau = None

    def evaluate(self, X):
        n = min(len(X), self.budget - self.fe)
        if n <= 0:
            raise Stop
        f = np.full(len(X), np.inf)
        f[:n] = np.nan_to_num(np.asarray(self.func(X[:n]), float), nan=1e300, posinf=1e300)
        self.fe += n
        i = int(np.argmin(f))
        if f[i] < self.best:
            self.best = float(f[i])
            self.xb = X[i].copy()
        return f

    def run(self, bees=True):
        try:
            self._hunt(bees)
            if bees:
                self._bees()
        except Stop:
            pass
        return self.xb, self.best

    def _hunt(self, bees):
        r, d = self.rng, self.d
        N0 = N = max(8, int(self.n0 * d))
        X = r.uniform(self.lo, self.hi, (N, d))
        if self.x0 is not None:
            X = np.clip(self.x0 + r.normal(0, 1, (N, d)), self.lo, self.hi)
        F = self.evaluate(X)
        o = np.argsort(F, kind="stable")
        Fr, FF = X[o].copy(), F[o].copy()
        T, FT = Fr.copy(), FF.copy()
        MC, k, slot, SR = np.ones(5), 0, 0, 0.5
        while self.fe < self.budget:
            o2 = np.argsort(FF, kind="stable")
            w = np.exp(-3.0 * np.arange(N) / N)
            ne = max(2, int(N * 0.7 * np.exp(-7 * SR)))
            mF = 0.4 + 0.25 * np.tanh(5 * SR)
            c = r.integers(N, size=N)
            p = r.integers(ne, size=N)
            p = np.where(p == c, (p + 1) % ne, p)
            a = o2[np.minimum(N - 1, np.searchsorted(np.cumsum(w), r.random(N) * w.sum()))]
            b = r.integers(N, size=N)
            for _ in range(20):
                bad = (b == p) | (b == a)
                if not bad.any():
                    break
                b[bad] = r.integers(N, size=bad.sum())
            fs = np.clip(r.normal(mF, 0.02, N), 0, 1)[:, None]
            cr = np.clip(r.normal(MC[r.integers(5, size=N)], 0.05), 0, 1)[:, None]
            V = Fr[c] + fs * (T[p] - Fr[c]) + fs * (Fr[a] - T[b])
            take = r.random((N, d)) < cr
            take[np.arange(N), r.integers(d, size=N)] = True
            U = np.where(take, V, Fr[c])
            out = (U < self.lo) | (U > self.hi)
            U = np.where(out, r.uniform(self.lo, self.hi, (N, d)), U)
            pre = (Fr.copy(), T.copy(), o2, w, ne, mF, V)
            f = self.evaluate(U)
            ok = np.nonzero(f <= FF[c])[0]
            gain = np.abs(FF[c[ok]] - f[ok])
            rate = take[ok].mean(1) if len(ok) else np.zeros(0)
            for i in ok:
                Fr[slot], FF[slot] = U[i], f[i]
                slot = (slot + 1) % N
            T, FT = np.vstack([T, U[ok]]), np.r_[FT, f[ok]]
            SR = len(ok) / N
            N = min(N, max(4, int((4.0 - N0) / self.budget * self.fe + N0)))
            keep = np.sort(np.argsort(FF, kind="stable")[:N])
            Fr, FF, slot = Fr[keep], FF[keep], slot % N
            if len(ok):
                if gain.sum() > 0:
                    MC[k] = 0.5 * (MC[k] + (gain @ rate ** 2) / max(gain @ rate, 1e-300))
                k = (k + 1) % 5
            o = np.argsort(FT, kind="stable")[:N]
            T, FT = T[o], FT[o]
            if self.cb:
                self.cb(self, "hunters", dict(Fr=Fr, FF=FF, T=T, FT=FT, N=N, SR=SR, mF=mF, ne=ne, MC=MC, pre=pre))
            lo, hi = min(FT[0], FF.min()), max(FT[-1], FF.max())
            Z = np.vstack([Fr, T])
            if bees and (np.max(np.ptp(Z, axis=0) / (self.hi - self.lo)) < self.tolx
                         or hi - lo < self.tolf * max(1.0, abs(lo))):
                self.tau = self.fe
                return

    def _bees(self):
        d = self.d
        P = Problem(-1, 0, d, self.lo, self.hi, np.zeros((1, d)), np.zeros((1, d, d)), np.zeros((1, d), np.int64),
                    np.zeros((3, d)), np.zeros(7), np.zeros(d), np.zeros(1))
        l0 = lam_def(d)
        lam = int(self.lam1 * l0)
        ball = 0
        while self.fe < self.budget:
            A = new_ball(P, self.s, lam)
            ball += 1
            go = True
            while go:
                X = np.empty((lam, d))
                pn = ball_sample(P, self.s, self.g, A, X)
                f = self.evaluate(X)
                if not np.isfinite(f).all():
                    raise Stop
                go = ball_tell(P, A, f, pn)
                if self.cb:
                    self.cb(self, "bees", dict(A=A, X=X, f=f, ball=ball))
            lam = max(l0, int(min(2 * lam, 10 * self.n0 * d, (self.budget - self.fe) // max(1, A.k[0]))))
