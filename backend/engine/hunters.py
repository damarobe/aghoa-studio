"""Hunter caste: the two-population differential evolution of L-SRTDE (Stanovov & Semenkin, 2024)."""
import numpy as np
from numba import njit

from .problems import ev, done
from .rng import rab, ri, rn, ru

J = dict(cache=True, nogil=True)

# integer state I:  [N, memory index k, slot, successes, elite size]
# float state   R:  [success rate, mean F]


@njit(**J)
def clip(v, a, b):
    return a if v < a else (b if v > b else v)


@njit(**J)
def argsort(f, n):
    return np.argsort(f[:n], kind="mergesort")


@njit(**J)
def init_pop(P, s, N):
    X = np.empty((N, P.d))
    F = np.empty(N)
    for i in range(N):
        for j in range(P.d):
            X[i, j] = rab(s, P.lo[j], P.hi[j])
        F[i] = ev(P, X[i])
    return X, F


@njit(**J)
def init_hunters(P, s, nf):
    N = int(nf * P.d)
    X, F = init_pop(P, s, N)
    o = argsort(F, N)
    d = P.d
    Fr = np.empty((N, d))
    FF = np.empty(N)
    T = np.empty((2 * N, d))
    FT = np.empty(2 * N)
    for i in range(N):
        Fr[i] = X[o[i]]
        FF[i] = F[o[i]]
        T[i] = Fr[i]
        FT[i] = FF[i]
    I = np.array([N, 0, 0, 0, 0])
    R = np.array([0.5, 0.0])
    return Fr, FF, T, FT, np.ones(5), I, R


@njit(**J)
def generation(P, s, g, H, N0, horizon, V, keep):
    """One round of N raids. H is the tuple from init_hunters. If keep, mutants are copied to V."""
    Fr, FF, T, FT, MC, I, R = H
    d = P.d
    N = I[0]
    o1 = argsort(FT, N)
    o2 = argsort(FF, N)
    cw = np.empty(N)
    S = 0.0
    for i in range(N):
        S += np.exp(-3.0 * i / N)
        cw[i] = S
    ne = max(2, int(N * 0.7 * np.exp(-7 * R[0])))
    mF = 0.4 + np.tanh(5 * R[0]) * 0.25
    I[4] = ne
    R[1] = mF
    u = np.empty(d)
    sc = np.empty(N)
    sd = np.empty(N)
    n = 0
    for it in range(N):
        c = ri(s, N)
        h = ri(s, 5)
        while True:
            p = o1[ri(s, ne)]
            if p != c:
                break
        while True:
            a = o2[min(N - 1, np.searchsorted(cw, ru(s) * S))]
            if a != p:
                break
        while True:
            b = o1[ri(s, N)]
            if b != p and b != a:
                break
        while True:
            F = mF + 0.02 * rn(s, g)
            if 0 <= F <= 1:
                break
        cr = clip(MC[h] + 0.05 * rn(s, g), 0.0, 1.0)
        jr = ri(s, d)
        ac = 0
        if keep:
            for j in range(d):
                V[it, j] = Fr[c, j] + F * (T[p, j] - Fr[c, j]) + F * (Fr[a, j] - T[b, j])
        for j in range(d):
            if j == jr or ru(s) < cr:
                v = Fr[c, j] + F * (T[p, j] - Fr[c, j]) + F * (Fr[a, j] - T[b, j])
                if v < P.lo[j] or v > P.hi[j]:
                    v = rab(s, P.lo[j], P.hi[j])
                u[j] = v
                ac += 1
            else:
                u[j] = Fr[c, j]
        f = ev(P, u)
        if f <= FF[c]:
            q = I[2]
            # as in the released code, the gain is read after the slot has been overwritten
            sd[n] = 0.0 if q == c else abs(FF[c] - f)
            sc[n] = ac / d
            T[N + n] = u
            FT[N + n] = f
            Fr[q] = u
            FF[q] = f
            I[2] = (q + 1) % N
            n += 1
    I[3] = n
    R[0] = n / N
    Nn = max(4, int((4.0 - N0) / horizon * P.st[2] + N0))
    M = N
    while M > Nn:
        w = 0
        for i in range(1, M):
            if FF[i] > FF[w]:
                w = i
        for i in range(w, M - 1):
            Fr[i] = Fr[i + 1]
            FF[i] = FF[i + 1]
        M -= 1
    if I[2] >= M:
        I[2] = 0
    if n:
        w = 0.0
        m1 = 0.0
        m2 = 0.0
        for i in range(n):
            w += sd[i]
            m1 += sd[i] * sc[i]
            m2 += sd[i] * sc[i] * sc[i]
        if w > 0:
            MC[I[1]] = 0.5 * (MC[I[1]] + (m2 / m1 if abs(m1 / w) > 1e-8 else 1.0))
        I[1] = (I[1] + 1) % 5
    o = argsort(FT, N + n)[:M]
    T2 = np.empty((M, d))
    F2 = np.empty(M)
    for i in range(M):
        T2[i] = T[o[i]]
        F2[i] = FT[o[i]]
    T[:M] = T2
    FT[:M] = F2
    I[0] = M


@njit(**J)
def collapsed(P, H, tolx, tolf):
    Fr, FF, T, FT, MC, I, R = H
    N = I[0]
    lo = min(FT[0], FF[:N].min())
    hi = max(FT[N - 1], FF[:N].max())
    w = 0.0
    for j in range(P.d):
        a = np.inf
        b = -np.inf
        for i in range(N):
            a = min(a, T[i, j], Fr[i, j])
            b = max(b, T[i, j], Fr[i, j])
        w = max(w, (b - a) / (P.hi[j] - P.lo[j]))
    return w < tolx or hi - lo < tolf * max(1.0, abs(lo))
