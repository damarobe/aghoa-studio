"""Test problems and evaluation bookkeeping shared by every compiled optimizer."""
import io
import os
import zipfile
from collections import namedtuple
from functools import lru_cache

import numpy as np
from numba import njit

from .cec17 import cec17
from .rng import make_rng, rab, rn, ri

NC = 200
PI = np.pi
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
J = dict(cache=True, nogil=True)

# st: [best, maxFE, fe, curve index, hand-over FE (or -1), value at hand-over, cancel flag]
Problem = namedtuple("Problem", "suite fid d lo hi Os M SS W st xb curve")

CLASSICAL = {1: "Sphere", 2: "Rosenbrock", 3: "Rastrigin", 4: "Ackley", 5: "Griewank", 6: "Schwefel", 7: "Lévy",
             8: "Zakharov", 9: "Bent cigar", 10: "Ellipsoid", 11: "HappyCat", 12: "Schaffer F7"}
_BOUND = [0, 100, 30, 5.12, 32.768, 600, 500, 10, 5, 100, 100, 5, 100]
XS = 420.9687463599825
CS = XS * np.sin(np.sqrt(XS))
CEC_NAMES = {
    1: "Bent cigar", 3: "Zakharov", 4: "Rosenbrock", 5: "Rastrigin", 6: "Schaffer F7", 7: "Lunacek bi-Rastrigin",
    8: "Non-continuous Rastrigin", 9: "Lévy", 10: "Schwefel", **{10 + i: f"Hybrid {i}" for i in range(1, 11)},
    **{20 + i: f"Composition {i}" for i in range(1, 11)}}
CEC = [1] + list(range(3, 31))


@njit(**J)
def classical(k, x, d):
    s = 0.0
    if k == 1:
        for i in range(d):
            s += x[i] * x[i]
    elif k == 2:
        for i in range(d - 1):
            a = x[i + 1] - x[i] * x[i]
            b = 1 - x[i]
            s += 100 * a * a + b * b
    elif k == 3:
        for i in range(d):
            s += x[i] * x[i] - 10 * np.cos(2 * PI * x[i]) + 10
    elif k == 4:
        a = 0.0
        b = 0.0
        for i in range(d):
            a += x[i] * x[i]
            b += np.cos(2 * PI * x[i])
        s = -20 * np.exp(-0.2 * np.sqrt(a / d)) - np.exp(b / d) + 20 + np.exp(1.0)
    elif k == 5:
        p = 1.0
        for i in range(d):
            s += x[i] * x[i] / 4000
            p *= np.cos(x[i] / np.sqrt(i + 1.0))
        s = 1 + s - p
    elif k == 6:
        for i in range(d):
            s += CS - x[i] * np.sin(np.sqrt(abs(x[i])))
    elif k == 7:
        w = 1 + (x[0] - 1) / 4
        s = np.sin(PI * w) ** 2
        for i in range(d - 1):
            w = 1 + (x[i] - 1) / 4
            s += (w - 1) ** 2 * (1 + 10 * np.sin(PI * w + 1) ** 2)
        w = 1 + (x[d - 1] - 1) / 4
        s += (w - 1) ** 2 * (1 + np.sin(2 * PI * w) ** 2)
    elif k == 8:
        b = 0.0
        for i in range(d):
            s += x[i] * x[i]
            b += 0.5 * (i + 1) * x[i]
        s += b * b + b ** 4
    elif k == 9:
        for i in range(d):
            s += (1e6 if i else 1.0) * x[i] * x[i]
    elif k == 10:
        for i in range(d):
            s += 10 ** (6.0 * i / (d - 1)) * x[i] * x[i]
    elif k == 11:
        a = 0.0
        b = 0.0
        for i in range(d):
            z = x[i] - 1
            a += z * z
            b += z
        s = abs(a - d) ** 0.25 + (0.5 * a + b) / d + 0.5
    elif k == 12:
        for i in range(d - 1):
            a = np.sqrt(x[i] * x[i] + x[i + 1] * x[i + 1])
            b = np.sin(50 * a ** 0.2)
            s += np.sqrt(a) * (1 + b * b)
        s = (s / (d - 1)) ** 2
    return s


@njit(**J)
def _optshift(k):
    return 1.0 if k == 2 or k == 7 else (XS if k == 6 else 0.0)


@njit(**J)
def _schwefel_box(t, n):
    p = 0.0
    for i in range(n):
        q = abs(t[i]) - 500
        if q > 0:
            p += q * q
            t[i] = 500.0 if t[i] > 0 else -500.0
    return p


_HYB = np.array([[0, 0, 0, 0, 0], [9, 2, 3, 0, 0], [10, 4, 12, 3, 0], [2, 5, 3, 6, 0], [11, 6, 3, 10, 0],
                 [7, 4, 2, 12, 3], [9, 6, 12, 11, 4]])
_BND = np.array(_BOUND)


@njit(**J)
def raw(P, x):
    """Error f(x) - f* without touching the evaluation counter."""
    d = P.d
    if P.suite == 17:
        return cec17(P.fid, x, d, P.Os, P.M, P.SS, P.W[0], P.W[1])
    if P.suite == 0:
        return classical(P.fid, x, d)
    t = P.W[0]
    M = P.M[0]
    for i in range(d):
        q = 0.0
        for k in range(d):
            q += M[i, k] * (x[k] - P.Os[0, k])
        t[i] = q
    if P.suite == 1:
        o = _optshift(P.fid)
        for i in range(d):
            t[i] += o
        pen = _schwefel_box(t, d) if P.fid == 6 else 0.0
        return classical(P.fid, t, d) + pen
    ng = 0
    while ng < 5 and _HYB[P.fid, ng]:
        ng += 1
    u = P.W[1]
    tot = 0.0
    p0 = 0
    for g in range(ng):
        b = _HYB[P.fid, g]
        n = d - p0 if g == ng - 1 else d // ng
        o = _optshift(b)
        for i in range(n):
            u[i] = t[P.SS[0, p0 + i]] * _BND[b] / 100 + o
        if b == 6:
            tot += _schwefel_box(u, n)
        tot += classical(b, u, n)
        p0 += n
    return tot


@njit(**J)
def ev(P, x):
    """Counted evaluation. Returns inf once the budget is spent."""
    st = P.st
    if st[2] >= st[1]:
        return np.inf
    f = raw(P, x)
    st[2] += 1
    if f != f:
        f = 1e300
    if f < st[0]:
        st[0] = f
        P.xb[:] = x
    k = int(st[3])
    while k < NC and st[2] >= np.floor((k + 1) * st[1] / NC):
        P.curve[k] = st[0]
        k += 1
    st[3] = k
    return f


@njit(**J)
def done(P):
    return P.st[2] >= P.st[1] or P.st[6] != 0


@njit(**J)
def prog(P):
    return min(1.0, P.st[2] / P.st[1])


@njit(**J)
def raw_many(P, X):
    out = np.empty(X.shape[0])
    for i in range(X.shape[0]):
        out[i] = raw(P, X[i])
    return out


# ------------------------------------------------------------------ construction
_zip = None


def _cec_text(name):
    global _zip
    if _zip is None:
        path = os.path.join(DATA, "cec2017_input.zip")
        if not os.path.exists(path):
            raise FileNotFoundError("data/cec2017_input.zip is missing")
        _zip = zipfile.ZipFile(path)
    return _zip.read(name)


@lru_cache(maxsize=None)
def cec_data(fid, d):
    if d not in (2, 10, 30, 50):
        raise ValueError("CEC 2017 data are packaged for d = 2, 10, 30 and 50.")
    if d == 2 and fid in list(range(11, 21)) + [29, 30]:
        raise ValueError("This CEC 2017 function is not defined for d = 2.")
    M = np.loadtxt(io.BytesIO(_cec_text(f"M_{fid}_D{d}.txt")))[:, :d].reshape(-1, d, d)
    Os = np.atleast_2d(np.loadtxt(io.BytesIO(_cec_text(f"shift_data_{fid}.txt"))))[:, :d]
    if 11 <= fid <= 20 or fid >= 29:
        S = np.loadtxt(io.BytesIO(_cec_text(f"shuffle_data_{fid}_D{d}.txt"))).astype(np.int64).reshape(-1, d)
    else:
        S = np.zeros((1, d), np.int64)
    return np.ascontiguousarray(Os), np.ascontiguousarray(M), np.ascontiguousarray(S)


@lru_cache(maxsize=256)
def _rotated(suite, fid, d):
    r, g = make_rng((999000 if suite == 2 else 777000) + fid * 100 + d)
    a, b = bounds(suite, fid)
    sh = np.array([0.5 * (a + b) + 0.4 * (b - a) * (2 * rab(r, 0.0, 1.0) - 1) for _ in range(d)])
    R = np.array([rn(r, g) for _ in range(d * d)]).reshape(d, d)
    for i in range(d):
        for j in range(i):
            R[i] -= (R[i] @ R[j]) * R[j]
        R[i] /= np.sqrt(R[i] @ R[i])
    p = np.arange(d)
    if suite == 2:
        for i in range(d):
            k = i + ri(r, d - i)
            p[i], p[k] = p[k], p[i]
    return sh.reshape(1, d), R.reshape(1, d, d), p.reshape(1, d).astype(np.int64)


def bounds(suite, fid):
    if suite in (17, 2):
        return -100.0, 100.0
    b = float(_BOUND[fid])
    return -b, (10.0 if fid == 8 else b)


def make_problem(suite, fid, d, budget):
    if suite == 17:
        Os, M, S = cec_data(fid, d)
    elif suite in (1, 2):
        Os, M, S = _rotated(suite, fid, d)
    else:
        Os, M, S = np.zeros((1, d)), np.zeros((1, d, d)), np.zeros((1, d), np.int64)
    a, b = bounds(suite, fid)
    st = np.array([np.inf, float(budget), 0.0, 0.0, -1.0, np.nan, 0.0])
    return Problem(suite, fid, d, np.full(d, a), np.full(d, b), Os, M, S, np.zeros((3, max(d, 2))), st, np.zeros(d),
                   np.full(NC, np.nan))


def optimum(suite, fid, d):
    """A known minimizer, where it lies in closed form."""
    if suite == 17:
        Os, M, _ = cec_data(fid, d)
        # the official code of f9 (Levy) has its minimum at z = 1, not at the shift vector
        return Os[0] + np.linalg.solve(M[0], np.ones(d)) if fid == 9 else Os[0].copy()
    if suite in (1, 2):
        return _rotated(suite, fid, d)[0][0].copy()
    return np.full(d, _optshift(fid))


def title(suite, fid):
    if suite == 17:
        return f"CEC 2017 f{fid}, {CEC_NAMES[fid]}"
    if suite == 2:
        return f"Partitioned hybrid {fid}"
    return CLASSICAL[fid] + (", shifted and rotated" if suite == 1 else "")


def catalogue():
    cec2 = [f for f in CEC if f <= 10 or 21 <= f <= 28]
    return [
        {"suite": 0, "name": "Classical", "dims": [2, 5, 10, 20, 30, 50], "free_dim": True,
         "functions": [{"id": k, "name": v, "d2": True} for k, v in CLASSICAL.items()]},
        {"suite": 1, "name": "Classical, shifted and rotated", "dims": [2, 5, 10, 20, 30, 50], "free_dim": True,
         "functions": [{"id": k, "name": v, "d2": True} for k, v in CLASSICAL.items() if k != 1]},
        {"suite": 17, "name": "CEC 2017", "dims": [2, 10, 30, 50], "free_dim": False,
         "functions": [{"id": k, "name": f"f{k} {CEC_NAMES[k]}", "d2": k in cec2} for k in CEC]},
        {"suite": 2, "name": "Partitioned hybrids", "dims": [10, 20, 30, 50], "free_dim": False,
         "functions": [{"id": k, "name": f"Hybrid {k}", "d2": False} for k in range(1, 7)]},
    ]
