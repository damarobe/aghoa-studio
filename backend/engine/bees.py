"""Bee caste: active CMA-ES with a boundary penalty and restarts (Hansen; Auger & Hansen)."""
from collections import namedtuple

import numpy as np
from numba import njit

from .hunters import clip
from .problems import ev, done
from .rng import rab, rn

J = dict(cache=True, nogil=True)
Ball = namedtuple("Ball", "lam mu w m pc ps C B D c k Xs Ys Fs hist")
# c: [sigma, cc, cs, c1, cmu, dsig, chi, mueff, penalty]   k: [generation, eig generation, len(hist)]


@njit(**J)
def gmax(lam, d):
    return int(100 + 150.0 * (d + 3) ** 2 / np.sqrt(lam)) + 3


@njit(**J)
def new_ball(P, s, lam):
    d = P.d
    m = np.empty(d)
    for j in range(d):
        m[j] = rab(s, P.lo[j], P.hi[j])
    mu = lam // 2
    w = np.zeros(lam)
    q = 0.0
    q2 = 0.0
    for i in range(mu):
        w[i] = np.log((lam + 1) / 2.0) - np.log(i + 1.0)
        q += w[i]
    for i in range(mu):
        w[i] /= q
        q2 += w[i] * w[i]
    me = 1 / q2
    cc = (4 + me / d) / (d + 4 + 2 * me / d)
    cs = (me + 2) / (d + me + 5)
    c1 = 2 / ((d + 1.3) ** 2 + me)
    cmu = min(1 - c1, 2 * (0.25 + me + 1 / me - 2) / ((d + 2.0) ** 2 + me))
    ds = 1 + 2 * max(0.0, np.sqrt((me - 1) / (d + 1)) - 1) + cs
    chi = np.sqrt(d) * (1 - 1.0 / (4 * d) + 1.0 / (21.0 * d * d))
    a = 0.0
    b = 0.0
    for i in range(mu, lam):
        w[i] = np.log((lam + 1) / 2.0) - np.log(i + 1.0)
        a += abs(w[i])
        b += w[i] * w[i]
    if a > 0:
        al = min(1 + c1 / cmu, 1 + 2 * (a * a / b) / (me + 2), (1 - c1 - cmu) / (d * cmu))
        for i in range(mu, lam):
            w[i] *= al / a
    c = np.array([0.3 * (P.hi[0] - P.lo[0]), cc, cs, c1, cmu, ds, chi, me, 0.0])
    return Ball(lam, mu, w, m, np.zeros(d), np.zeros(d), np.eye(d), np.eye(d), np.ones(d), c, np.zeros(3, np.int64),
                np.zeros((lam, d)), np.zeros((lam, d)), np.zeros(lam), np.empty(gmax(lam, d)))


@njit(**J)
def _whiten(A, y, out, t, d):
    for j in range(d):
        q = 0.0
        for i in range(d):
            q += A.B[i, j] * y[i]
        t[j] = q / A.D[j]
    for i in range(d):
        q = 0.0
        for j in range(d):
            q += A.B[i, j] * t[j]
        out[i] = q


@njit(**J)
def _update(A, o, d):
    c = A.c
    sg, cc, cs, c1, cmu, ds, chi, me = c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]
    lam = A.lam
    yw = np.zeros(d)
    for i in range(A.mu):
        for j in range(d):
            yw[j] += A.w[i] * A.Ys[o[i], j]
    q = np.empty(d)
    t = np.empty(d)
    _whiten(A, yw, q, t, d)
    a = np.sqrt(cs * (2 - cs) * me)
    n = 0.0
    for j in range(d):
        A.m[j] += sg * yw[j]
        A.ps[j] = (1 - cs) * A.ps[j] + a * q[j]
        n += A.ps[j] ** 2
    n = np.sqrt(n)
    A.k[0] += 1
    h = n / np.sqrt(1 - (1 - cs) ** (2.0 * A.k[0])) < (1.4 + 2.0 / (d + 1)) * chi
    a = np.sqrt(cc * (2 - cc) * me) if h else 0.0
    for j in range(d):
        A.pc[j] = (1 - cc) * A.pc[j] + a * yw[j]
    wi = np.empty(lam)
    sw = 0.0
    for i in range(lam):
        sw += A.w[i]
        wi[i] = cmu * A.w[i]
        if A.w[i] < 0:
            _whiten(A, A.Ys[o[i]], q, t, d)
            r = 0.0
            for j in range(d):
                r += q[j] * q[j]
            wi[i] *= d / (r + 1e-300)
    old = 1 - c1 - cmu * sw + (0.0 if h else c1 * cc * (2 - cc))
    C = A.C
    for i in range(d):
        for j in range(i + 1):
            C[i, j] = C[i, j] * old + c1 * A.pc[i] * A.pc[j]
    for k in range(lam):
        y = A.Ys[o[k]]
        v = wi[k]
        for i in range(d):
            z = v * y[i]
            for j in range(i + 1):
                C[i, j] += z * y[j]
    for i in range(d):
        for j in range(i):
            C[j, i] = C[i, j]
    c[0] = sg * np.exp(min(1.0, (cs / ds) * (n / chi - 1)))
    if (A.k[0] - A.k[1]) * (c1 + cmu) * d * 10 >= 1:
        A.k[1] = A.k[0]
        if np.all(np.isfinite(C)):
            e, B = np.linalg.eigh(C)
            A.B[:, :] = B
            for i in range(d):
                A.D[i] = np.sqrt(max(e[i], 1e-300))


@njit(**J)
def ball_sample(P, s, g, A, X):
    """Draw the lambda points of one generation. X receives them clipped to the box."""
    d = P.d
    z = np.empty(d)
    pn = np.zeros(A.lam)
    for k in range(A.lam):
        for j in range(d):
            z[j] = A.D[j] * rn(s, g)
        for i in range(d):
            y = 0.0
            for j in range(d):
                y += A.B[i, j] * z[j]
            A.Ys[k, i] = y
            x = A.m[i] + A.c[0] * y
            A.Xs[k, i] = x
            X[k, i] = clip(x, P.lo[i], P.hi[i])
            pn[k] += (x - X[k, i]) ** 2
    return pn


@njit(**J)
def ball_step(P, s, g, A):
    """One generation of the heat ball. Returns False when the ball has ended."""
    X = np.empty((A.lam, P.d))
    f = np.empty(A.lam)
    pn = ball_sample(P, s, g, A, X)
    for k in range(A.lam):
        f[k] = ev(P, X[k])
        if done(P) and not np.isfinite(f[k]):
            A.Fs[k:] = np.inf
            return False
    return ball_tell(P, A, f, pn)


@njit(**J)
def ball_tell(P, A, f, pn):
    """Rank the sample, update the ball and test whether it has ended."""
    d = P.d
    lam = A.lam
    c = A.c
    r = np.sort(f)
    tr = 0.0
    for j in range(d):
        tr += A.C[j, j] / d
    c[8] = max(2 * (r[(3 * lam) // 4] - r[lam // 4]) / (c[0] * c[0] * tr + 1e-300), c[8] * 0.9)
    for k in range(lam):
        A.Fs[k] = f[k] + (c[8] * pn[k] if pn[k] > 0 else 0.0)
    _update(A, np.argsort(A.Fs, kind="mergesort"), d)
    n = A.k[2]
    A.hist[n] = r[0]
    n += 1
    A.k[2] = n
    if not (0 < c[0] < 1e30):
        return False
    mx = A.D.max()
    if mx / A.D.min() > 1e7 or c[0] * mx < 1e-12 * (P.hi[0] - P.lo[0]):
        return False
    hl = 10 + int(np.ceil(30.0 * d / lam))
    if n >= hl:
        a = A.hist[n - hl:n].min()
        b = A.hist[n - hl:n].max()
        if max(b, r[lam - 1]) - min(a, r[0]) < 1e-12 or b == a:
            return False
    if A.k[0] > 100 + 150.0 * (d + 3) ** 2 / np.sqrt(lam):
        return False
    st = int(120 + 30.0 * d / lam)
    if n > 2 * st + 20:
        if np.sort(A.hist[n - 20:n])[10] >= np.sort(A.hist[n - st - 20:n - st])[10]:
            return False
    return True


@njit(**J)
def lam_def(d):
    return 4 + int(3 * np.log(d))


@njit(**J)
def bee_phase(P, s, g, lm, cap, aware):
    """Restarted balls until the budget ends. cap = 0 means no cap on the ball size."""
    l0 = lam_def(P.d)
    lam = int(lm * l0)
    while not done(P):
        A = new_ball(P, s, lam)
        while not done(P) and ball_step(P, s, g, A):
            pass
        n = 2 * lam
        if cap:
            n = min(n, cap)
        if aware:
            n = max(l0, min(n, int((P.st[1] - P.st[2]) // max(1, A.k[0]))))
        lam = n
