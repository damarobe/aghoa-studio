"""Complete compiled optimizers. Each takes (P, s, g, opt) and fills P.st, P.xb and P.curve."""
import numpy as np
from numba import njit

from .bees import ball_step, bee_phase, lam_def, new_ball
from .hunters import argsort, clip, collapsed, generation, init_hunters, init_pop
from .problems import NC, done, ev, prog
from .rng import rab, rcauchy, ri, rn, ru

J = dict(cache=True, nogil=True)
_V = np.zeros((1, 1))


# opt for the AGHOA family: [N0/d, first ball factor, tolx, tolf, s_min, s_max, eta, nu, burn-in]
AGHOA_OPT = np.array([20.0, 10.0, 1e-10, 1e-12, 0.2, 0.8, 0.3, 0.02, 0.1])


@njit(**J)
def run_aghoa2(P, s, g, opt):
    """AGHOA-II: hunters until collapse, then bees."""
    H = init_hunters(P, s, opt[0])
    N0 = int(opt[0] * P.d)
    V = np.zeros((1, 1))
    while not done(P):
        generation(P, s, g, H, N0, P.st[1], V, False)
        if collapsed(P, H, opt[2], opt[3]):
            break
    if P.st[2] < P.st[1]:
        P.st[4] = P.st[2]
        P.st[5] = P.st[0]
        bee_phase(P, s, g, opt[1], 10 * N0, True)


@njit(**J)
def run_lsrtde(P, s, g, opt):
    H = init_hunters(P, s, opt[0])
    N0 = int(opt[0] * P.d)
    V = np.zeros((1, 1))
    while not done(P):
        generation(P, s, g, H, N0, P.st[1], V, False)


@njit(**J)
def run_ipop(P, s, g, opt):
    bee_phase(P, s, g, 1.0, 0, False)


@njit(**J)
def run_bees10(P, s, g, opt):
    bee_phase(P, s, g, opt[1], 0, False)


@njit(**J)
def insert_mark(H, x, f):
    T, FT, N = H[2], H[3], H[5][0]
    w = 0
    for i in range(1, N):
        if FT[i] > FT[w]:
            w = i
    if f < FT[w]:
        T[w] = x
        FT[w] = f


@njit(**J)
def run_aghoa2c(P, s, g, opt):
    """AGHOA-II/c: both castes at once with the entropic share."""
    H = init_hunters(P, s, opt[0])
    N0 = int(opt[0] * P.d)
    V = np.zeros((1, 1))
    d = P.d
    l0 = lam_def(d)
    lam = int(opt[1] * l0)
    A = new_ball(P, s.copy(), 4)
    active = False
    retired = False
    quota = 0.0
    zeta = 0.0
    share = 0.5
    bx = np.zeros(d)
    bf = np.inf
    while not done(P):
        g0 = P.st[0]
        fe = P.st[2]
        generation(P, s, g, H, N0, P.st[1], V, False)
        g1 = P.st[0]
        if not retired and prog(P) >= opt[8]:
            quota += (P.st[2] - fe) * share / (1 - share)
            while quota >= lam and not done(P) and not retired:
                if not active:
                    A = new_ball(P, s, lam)
                    active = True
                    bf = np.inf
                fe = P.st[2]
                go = ball_step(P, s, g, A)
                quota -= P.st[2] - fe
                i = np.argmin(A.Fs)
                if A.Fs[i] < bf:
                    bf = A.Fs[i]
                    for j in range(d):
                        bx[j] = clip(A.Xs[i, j], P.lo[j], P.hi[j])
                if not go:
                    insert_mark(H, bx, bf)
                    active = False
                    n = min(2.0 * lam, 10.0 * N0, np.floor((P.st[1] - P.st[2]) * share / max(1, A.k[0])))
                    if n < l0:
                        retired = True
                        n = l0
                    lam = int(n)
        zeta = (1 - opt[7]) * zeta + opt[6] * ((1.0 if P.st[0] < g1 else 0.0) - (1.0 if g1 < g0 else 0.0))
        share = opt[4] + (opt[5] - opt[4]) / (1 + np.exp(-zeta))


@njit(**J)
def _shade(P, s, g, jso):
    d = P.d
    N0 = int(np.floor(25 * np.log(d) * np.sqrt(d) + 0.5)) if jso else 18 * d
    N = N0
    K = 5 if jso else 6
    ar = 1.0 if jso else 2.6
    X, F = init_pop(P, s, N)
    A = np.empty((int(ar * N) + 1, d))
    nA = 0
    MF = np.full(K, 0.3 if jso else 0.5)
    MC = np.full(K, 0.8 if jso else 0.5)
    if jso:
        MF[K - 1] = MC[K - 1] = 0.9
    k = 0
    U = np.empty((N, d))
    sf = np.empty(N)
    sc = np.empty(N)
    while not done(P):
        pr = prog(P)
        p = 0.25 - 0.125 * pr if jso else 0.11
        o = argsort(F, N)
        npb = max(2, int(np.floor(p * N + 0.5)))
        for i in range(N):
            h = ri(s, K)
            cr = 0.0 if MC[h] < 0 else clip(MC[h] + 0.1 * rn(s, g), 0.0, 1.0)
            while True:
                f = rcauchy(s, MF[h], 0.1)
                if f > 0:
                    break
            f = min(f, 1.0)
            fw = f
            if jso:
                if pr < 0.25:
                    cr = max(cr, 0.7)
                elif pr < 0.5:
                    cr = max(cr, 0.6)
                if pr < 0.6 and f > 0.7:
                    f = 0.7
                fw = 0.7 * f if pr < 0.2 else (0.8 * f if pr < 0.4 else 1.2 * f)
            pb = o[ri(s, npb)]
            while True:
                a = ri(s, N)
                if a != i:
                    break
            while True:
                b = ri(s, N + nA)
                if b != i and b != a:
                    break
            jr = ri(s, d)
            sf[i] = f
            sc[i] = cr
            for j in range(d):
                v = X[i, j]
                if j == jr or ru(s) < cr:
                    xb = X[b, j] if b < N else A[b - N, j]
                    v = X[i, j] + fw * (X[pb, j] - X[i, j]) + f * (X[a, j] - xb)
                    if v < P.lo[j]:
                        v = 0.5 * (P.lo[j] + X[i, j])
                    elif v > P.hi[j]:
                        v = 0.5 * (P.hi[j] + X[i, j])
                U[i, j] = v
        a1 = a2 = b1 = b2 = mx = 0.0
        hit = False
        cap = int(ar * N)
        for i in range(N):
            f = ev(P, U[i])
            if f <= F[i]:
                if f < F[i]:
                    if nA < cap:
                        A[nA] = X[i]
                        nA += 1
                    elif nA:
                        A[ri(s, nA)] = X[i]
                    w = F[i] - f
                    hit = True
                    a1 += w * sf[i]
                    a2 += w * sf[i] * sf[i]
                    b1 += w * sc[i]
                    b2 += w * sc[i] * sc[i]
                    mx = max(mx, sc[i])
                F[i] = f
                X[i] = U[i]
        if hit:
            nf = a2 / a1
            nc = -1.0 if MC[k] < 0 or mx == 0 else b2 / b1
            if jso:
                if k < K - 1:
                    MF[k] = 0.5 * (MF[k] + nf)
                    MC[k] = -1.0 if nc < 0 else 0.5 * (MC[k] + nc)
                k = (k + 1) % (K - 1)
            else:
                MF[k] = nf
                MC[k] = nc
                k = (k + 1) % K
        Nn = max(4, int(np.floor(N0 + (4.0 - N0) * prog(P) + 0.5)))
        if Nn < N:
            o = argsort(F, N)[:Nn].copy()
            X[:Nn] = X[o]
            F[:Nn] = F[o]
            N = Nn
            while nA > int(ar * N):
                q = ri(s, nA)
                A[q] = A[nA - 1]
                nA -= 1


@njit(**J)
def run_lshade(P, s, g, opt):
    _shade(P, s, g, False)


@njit(**J)
def run_jso(P, s, g, opt):
    _shade(P, s, g, True)


@njit(**J)
def run_pso(P, s, g, opt):
    N, d = 40, P.d
    X, F = init_pop(P, s, N)
    V = np.zeros((N, d))
    B = X.copy()
    FB = F.copy()
    gb = P.xb.copy()
    fg = P.st[0]
    while not done(P):
        for i in range(N):
            for j in range(d):
                vm = 0.2 * (P.hi[j] - P.lo[j])
                V[i, j] = clip(0.729 * V[i, j] + 1.49445 * ru(s) * (B[i, j] - X[i, j])
                               + 1.49445 * ru(s) * (gb[j] - X[i, j]), -vm, vm)
                X[i, j] = clip(X[i, j] + V[i, j], P.lo[j], P.hi[j])
            f = ev(P, X[i])
            if f < FB[i]:
                FB[i] = f
                B[i] = X[i]
        for i in range(N):
            if FB[i] < fg:
                fg = FB[i]
                gb[:] = B[i]


@njit(**J)
def run_de(P, s, g, opt):
    N, d = 40, P.d
    X, F = init_pop(P, s, N)
    U = X.copy()
    while not done(P):
        for i in range(N):
            while True:
                a = ri(s, N)
                if a != i:
                    break
            while True:
                b = ri(s, N)
                if b != i and b != a:
                    break
            while True:
                c = ri(s, N)
                if c != i and c != a and c != b:
                    break
            jr = ri(s, d)
            for j in range(d):
                U[i, j] = clip(X[a, j] + 0.5 * (X[b, j] - X[c, j]), P.lo[j], P.hi[j]) if j == jr or ru(s) < 0.9 \
                    else X[i, j]
        for i in range(N):
            f = ev(P, U[i])
            if f <= F[i]:
                F[i] = f
                X[i] = U[i]


@njit(**J)
def _abc_try(P, s, X, F, T, i, S):
    d = P.d
    while True:
        k = ri(s, S)
        if k != i:
            break
    j = ri(s, d)
    u = X[i].copy()
    u[j] = clip(u[j] + rab(s, -1.0, 1.0) * (u[j] - X[k, j]), P.lo[j], P.hi[j])
    f = ev(P, u)
    if f < F[i]:
        T[i] = 0
    else:
        T[i] += 1
    if f <= F[i]:
        F[i] = f
        X[i] = u


@njit(**J)
def run_abc(P, s, g, opt):
    S, d = 20, P.d
    X, F = init_pop(P, s, S)
    T = np.zeros(S, np.int64)
    q = np.empty(S)
    while not done(P):
        for i in range(S):
            _abc_try(P, s, X, F, T, i, S)
        tot = 0.0
        for i in range(S):
            q[i] = 1 / (1 + F[i]) if F[i] >= 0 else 1 + abs(F[i])
            tot += q[i]
        for _ in range(S):
            t = ru(s) * tot
            i = 0
            while i < S - 1:
                t -= q[i]
                if t <= 0:
                    break
                i += 1
            _abc_try(P, s, X, F, T, i, S)
        m = np.argmax(T)
        if T[m] >= S * d:
            for j in range(d):
                X[m, j] = rab(s, P.lo[j], P.hi[j])
            F[m] = ev(P, X[m])
            T[m] = 0


@njit(**J)
def run_gwo(P, s, g, opt):
    N, d = 40, P.d
    X, F = init_pop(P, s, N)
    L = np.zeros((3, d))
    fl = np.full(3, np.inf)
    while True:
        for i in range(N):
            if F[i] < fl[0]:
                fl[2], fl[1], fl[0] = fl[1], fl[0], F[i]
                L[2], L[1], L[0] = L[1].copy(), L[0].copy(), X[i].copy()
            elif fl[0] < F[i] < fl[1]:
                fl[2], fl[1] = fl[1], F[i]
                L[2], L[1] = L[1].copy(), X[i].copy()
            elif fl[1] < F[i] < fl[2]:
                fl[2] = F[i]
                L[2] = X[i]
        if done(P):
            return
        a = 2 * (1 - prog(P))
        for i in range(N):
            for j in range(d):
                q = 0.0
                for k in range(3):
                    A = 2 * a * ru(s) - a
                    C = 2 * ru(s)
                    q += L[k, j] - A * abs(C * L[k, j] - X[i, j])
                X[i, j] = clip(q / 3, P.lo[j], P.hi[j])
            F[i] = ev(P, X[i])


@njit(**J)
def _levy(s, g):
    # beta = 1.5; the constant is Mantegna's sigma
    while True:
        v = abs(rn(s, g))
        if v != 0:
            break
    return 0.6965745025576968 * rn(s, g) / v ** (1 / 1.5)


@njit(**J)
def run_aghoa1(P, s, g, opt):
    """AGHOA-I, from its published specification."""
    N, d, Nh, Nb, K, Ng = 40, P.d, 16, 24, 4, 6
    X, F = init_pop(P, s, N)
    lo = np.zeros((K, d))
    hi = np.zeros((K, d))
    el = np.zeros((K, d))
    cnt = np.zeros(K, np.int64)
    asg = np.zeros(N, np.int64)
    Dl = np.zeros(d)
    Dh = np.zeros(d)
    fg = P.st[0]
    stall = 0
    t = 0
    Y = np.empty((N, d))
    FY = np.empty(N)
    while P.st[2] + N <= P.st[1] and not done(P):
        pi = prog(P)
        al, ga, th = 0.01 * (1 - pi), 0.05 * (1 - pi), 0.15 * (1 - pi)
        o = argsort(F, N)
        if t % 10 == 0:
            q = np.arange(N)
            C = np.empty((K, d))
            for k in range(K):
                r = k + ri(s, N - k)
                q[k], q[r] = q[r], q[k]
                C[k] = X[q[k]]
            for _ in range(8):
                for i in range(N):
                    b = np.inf
                    for k in range(K):
                        z = 0.0
                        for j in range(d):
                            z += (X[i, j] - C[k, j]) ** 2
                        if z < b:
                            b = z
                            asg[i] = k
                for k in range(K):
                    c = 0
                    m = np.zeros(d)
                    for i in range(N):
                        if asg[i] == k:
                            c += 1
                            for j in range(d):
                                m[j] += X[i, j]
                    cnt[k] = c
                    if c:
                        C[k] = m / c
                    else:
                        C[k] = X[ri(s, N)]
            for k in range(K):
                if cnt[k]:
                    fb = np.inf
                    lo[k] = np.inf
                    hi[k] = -np.inf
                    for i in range(N):
                        if asg[i] == k:
                            if F[i] < fb:
                                fb = F[i]
                                el[k] = X[i]
                            for j in range(d):
                                lo[k, j] = min(lo[k, j], X[i, j])
                                hi[k, j] = max(hi[k, j], X[i, j])
                    for j in range(d):
                        w = 0.1 * (P.hi[j] - P.lo[j])
                        lo[k, j] = max(P.lo[j], lo[k, j] - w)
                        hi[k, j] = min(P.hi[j], hi[k, j] + w)
                        if hi[k, j] <= lo[k, j]:
                            hi[k, j] = lo[k, j] + 1e-12
            ks = asg[o[0]]
            Dl[:] = lo[ks]
            Dh[:] = hi[ks]
            if cnt[ks] >= 2:
                js = np.argmax(Dh - Dl)
                m = np.median(X[asg == ks][:, js])
                if X[o[0], js] <= m:
                    Dh[js] = m
                else:
                    Dl[js] = m
        occ = np.nonzero(cnt)[0]
        sd = np.std(F) + 1e-12
        for h in range(Nh):
            i = o[Nb + h]
            k = occ[h % len(occ)]
            if ru(s) < 0.35:
                for j in range(d):
                    Y[i, j] = X[i, j] + al * _levy(s, g) * (P.hi[j] - P.lo[j])
            elif ru(s) < 0.5:
                for j in range(d):
                    Y[i, j] = X[i, j] + ru(s) * (el[k, j] - X[i, j]) + al * _levy(s, g) * (hi[k, j] - lo[k, j])
            else:
                for j in range(d):
                    Y[i, j] = rab(s, lo[k, j], hi[k, j])
        for b in range(Nb):
            i = o[b]
            for j in range(d):
                y = clip(X[i, j] + ru(s) * (X[o[0], j] - X[i, j]) + ga * rn(s, g) * (P.hi[j] - P.lo[j]), P.lo[j], P.hi[j])
                if b < Ng:
                    y = clip(y, Dl[j], Dh[j])
                Y[i, j] = y
        for i in range(N):
            for j in range(d):
                Y[i, j] = clip(Y[i, j], P.lo[j], P.hi[j])
            FY[i] = ev(P, Y[i])
        for q in range(N):
            i = o[q]
            ok = FY[i] <= F[i]
            if not ok and q >= Nb and th > 0:
                ok = ru(s) < np.exp(-(FY[i] - F[i]) / (sd * th))
            if ok:
                X[i] = Y[i]
                F[i] = FY[i]
        cb = F.min()
        if cb < fg:
            fg = cb
            stall = 0
        else:
            stall += 1
            if stall >= 25:
                oo = argsort(F, N)
                for q in range(4):
                    i = oo[N - 1 - q]
                    for j in range(d):
                        X[i, j] = rab(s, P.lo[j], P.hi[j])
                    F[i] = ev(P, X[i])
                stall = 0
        t += 1


# key: (compiled function, display name, name in the C++ study code)
ALGS = {
    "aghoa2": (run_aghoa2, "AGHOA-II", "aghoa2s"),
    "aghoa2c": (run_aghoa2c, "AGHOA-II/c", "aghoa2"),
    "lsrtde": (run_lsrtde, "L-SRTDE", "lsrtde"),
    "jso": (run_jso, "jSO", "jso"),
    "lshade": (run_lshade, "L-SHADE", "lshade"),
    "ipop": (run_ipop, "IPOP-CMA-ES", "ipop"),
    "de": (run_de, "DE", "de"),
    "abc": (run_abc, "ABC", "abc"),
    "pso": (run_pso, "PSO", "pso"),
    "gwo": (run_gwo, "GWO", "gwo"),
    "aghoa1": (run_aghoa1, "AGHOA-I", "aghoa1"),
}


def finish(P):
    """Fill the unreached part of the curve and return it."""
    c = P.curve
    c[np.isnan(c)] = P.st[0]
    return c
