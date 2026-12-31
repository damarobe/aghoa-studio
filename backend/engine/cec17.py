"""CEC 2017 bound-constrained suite, transcribed from the official C code (N. Awad et al.).

y and z are the shared work vectors of the C program. They are kept because two functions of the
official code read y after a call that was not meant to change it (Schaffer F7 inside the hybrids,
and f6, which therefore evaluates shifted but unrotated variables). Changing that would change the
suite.
"""
import numpy as np
from numba import njit

E_ = 2.7182818284590452353602874713526625
PI = 3.1415926535897932384626433832795029
_WA = 0.5 ** np.arange(21)
_WB = 3.0 ** np.arange(21)
_WC = float(np.sum(_WA * np.cos(2 * PI * _WB * 0.5)))
J = dict(cache=True, nogil=True)


@njit(**J)
def sr(x, n, Os, M, rate, s, r, y, z):
    if r:
        if s:
            for i in range(n):
                y[i] = (x[i] - Os[i]) * rate
        else:
            for i in range(n):
                y[i] = x[i] * rate
        for i in range(n):
            z[i] = 0.0
        for i in range(n):
            q = 0.0
            for j in range(n):
                q += y[j] * M[i, j]
            z[i] = q
    elif s:
        for i in range(n):
            z[i] = (x[i] - Os[i]) * rate
    else:
        for i in range(n):
            z[i] = x[i] * rate


@njit(**J)
def basic(k, x, n, Os, M, s, r, y, z):
    """Base function k. Codes: see BASE below."""
    f = 0.0
    if k == 0:  # bent cigar
        sr(x, n, Os, M, 1.0, s, r, y, z)
        f = z[0] * z[0]
        for i in range(1, n):
            f += 1e6 * z[i] * z[i]
    elif k == 1:  # sum of different powers
        sr(x, n, Os, M, 1.0, s, r, y, z)
        for i in range(n):
            f += abs(z[i]) ** (i + 1)
    elif k == 2:  # zakharov
        sr(x, n, Os, M, 1.0, s, r, y, z)
        b = 0.0
        for i in range(n):
            f += z[i] * z[i]
            b += 0.5 * (i + 1) * z[i]
        f += b * b + b * b * b * b
    elif k == 3:  # rosenbrock
        sr(x, n, Os, M, 2.048 / 100.0, s, r, y, z)
        z[0] += 1.0
        for i in range(n - 1):
            z[i + 1] += 1.0
            a = z[i] * z[i] - z[i + 1]
            b = z[i] - 1.0
            f += 100.0 * a * a + b * b
    elif k == 4:  # rastrigin (also the "non-continuous" one, whose rounding the official code discards)
        sr(x, n, Os, M, 5.12 / 100.0, s, r, y, z)
        for i in range(n):
            f += z[i] * z[i] - 10.0 * np.cos(2.0 * PI * z[i]) + 10.0
    elif k == 5:  # schaffer F7
        sr(x, n, Os, M, 1.0, s, r, y, z)
        for i in range(n - 1):
            z[i] = np.sqrt(y[i] * y[i] + y[i + 1] * y[i + 1])
            t = np.sin(50.0 * z[i] ** 0.2)
            q = np.sqrt(z[i])
            f += q + q * t * t
        f = f * f / (n - 1) / (n - 1)
    elif k == 6:  # lunacek bi-rastrigin
        mu0 = 2.5
        sc = 1.0 - 1.0 / (2.0 * np.sqrt(n + 20.0) - 8.2)
        mu1 = -np.sqrt((mu0 * mu0 - 1.0) / sc)
        for i in range(n):
            y[i] = x[i] - Os[i] if s else x[i]
        a = 0.0
        b = 0.0
        for i in range(n):
            y[i] *= 0.1
            t = 2 * y[i]
            if Os[i] < 0.0:
                t = -t
            z[i] = t
            q = t + mu0 - mu0
            a += q * q
            q = t + mu0 - mu1
            b += q * q
        b = b * sc + n
        c = 0.0
        if r:
            for i in range(n):
                q = 0.0
                for j in range(n):
                    q += z[j] * M[i, j]
                y[i] = q
            for i in range(n):
                c += np.cos(2.0 * PI * y[i])
        else:
            for i in range(n):
                c += np.cos(2.0 * PI * z[i])
        f = min(a, b) + 10.0 * (n - c)
    elif k == 7:  # levy
        sr(x, n, Os, M, 1.0, s, r, y, z)
        w = 1.0 + (z[0] - 1.0) / 4.0
        f = np.sin(PI * w) ** 2
        for i in range(n - 1):
            w = 1.0 + (z[i] - 1.0) / 4.0
            f += (w - 1) ** 2 * (1 + 10 * np.sin(PI * w + 1) ** 2)
        w = 1.0 + (z[n - 1] - 1.0) / 4.0
        f += (w - 1) ** 2 * (1 + np.sin(2 * PI * w) ** 2)
    elif k == 8:  # schwefel
        sr(x, n, Os, M, 10.0, s, r, y, z)
        for i in range(n):
            v = z[i] + 420.9687462275036
            if v > 500:
                q = 500.0 - np.fmod(v, 500.0)
                f -= q * np.sin(np.sqrt(q))
                t = (v - 500.0) / 100
                f += t * t / n
            elif v < -500:
                q = np.fmod(abs(v), 500.0)
                f -= (-500.0 + q) * np.sin(np.sqrt(500.0 - q))
                t = (v + 500.0) / 100
                f += t * t / n
            else:
                f -= v * np.sin(np.sqrt(abs(v)))
        f += 418.9828872724338 * n
    elif k == 9:  # high conditioned elliptic
        sr(x, n, Os, M, 1.0, s, r, y, z)
        for i in range(n):
            f += 10.0 ** (6.0 * i / (n - 1)) * z[i] * z[i]
    elif k == 10:  # discus
        sr(x, n, Os, M, 1.0, s, r, y, z)
        f = 1e6 * z[0] * z[0]
        for i in range(1, n):
            f += z[i] * z[i]
    elif k == 11:  # ackley
        sr(x, n, Os, M, 1.0, s, r, y, z)
        a = 0.0
        b = 0.0
        for i in range(n):
            a += z[i] * z[i]
            b += np.cos(2.0 * PI * z[i])
        f = E_ - 20.0 * np.exp(-0.2 * np.sqrt(a / n)) - np.exp(b / n) + 20.0
    elif k == 12:  # weierstrass
        sr(x, n, Os, M, 0.5 / 100.0, s, r, y, z)
        for i in range(n):
            for j in range(21):
                f += _WA[j] * np.cos(2.0 * PI * _WB[j] * (z[i] + 0.5))
        f -= n * _WC
    elif k == 13:  # griewank
        sr(x, n, Os, M, 6.0, s, r, y, z)
        a = 0.0
        p = 1.0
        for i in range(n):
            a += z[i] * z[i]
            p *= np.cos(z[i] / np.sqrt(1.0 + i))
        f = 1.0 + a / 4000.0 - p
    elif k == 14:  # katsuura
        sr(x, n, Os, M, 5.0 / 100.0, s, r, y, z)
        c = float(n) ** 1.2
        f = 1.0
        for i in range(n):
            t = 0.0
            a = 1.0
            for j in range(32):
                a *= 2.0
                q = a * z[i]
                t += abs(q - np.floor(q + 0.5)) / a
            f *= (1.0 + (i + 1) * t) ** (10.0 / c)
        a = 10.0 / n / n
        f = f * a - a
    elif k == 15:  # griewank-rosenbrock
        sr(x, n, Os, M, 5.0 / 100.0, s, r, y, z)
        for i in range(n):
            z[i] += 1.0
        for i in range(n):
            nx = z[(i + 1) % n]
            a = z[i] * z[i] - nx
            b = z[i] - 1.0
            t = 100.0 * a * a + b * b
            f += t * t / 4000.0 - np.cos(t) + 1.0
    elif k == 16:  # expanded schaffer F6
        sr(x, n, Os, M, 1.0, s, r, y, z)
        for i in range(n):
            nx = z[(i + 1) % n]
            q = z[i] * z[i] + nx * nx
            a = np.sin(np.sqrt(q)) ** 2
            b = 1.0 + 0.001 * q
            f += 0.5 + (a - 0.5) / (b * b)
    elif k == 17 or k == 18:  # happycat, hgbat
        sr(x, n, Os, M, 5.0 / 100.0, s, r, y, z)
        a = 0.0
        b = 0.0
        for i in range(n):
            q = z[i] - 1.0
            a += q * q
            b += q
        if k == 17:
            f = abs(a - n) ** 0.25
        else:
            f = np.sqrt(abs(a * a - b * b))
        f += (0.5 * a + b) / n + 0.5
    return f


# hybrids f11..f20: group fractions and base functions
_HN = np.array([3, 3, 3, 4, 4, 4, 5, 5, 5, 6])
_HP = np.array([[.2, .4, .4, 0, 0, 0], [.3, .3, .4, 0, 0, 0], [.3, .3, .4, 0, 0, 0], [.2, .2, .2, .4, 0, 0],
                [.2, .2, .3, .3, 0, 0], [.2, .2, .3, .3, 0, 0], [.1, .2, .2, .2, .3, 0], [.2, .2, .2, .2, .2, 0],
                [.2, .2, .2, .2, .2, 0], [.1, .1, .2, .2, .2, .2]])
_HF = np.array([[2, 3, 4, 0, 0, 0], [9, 8, 0, 0, 0, 0], [0, 3, 6, 0, 0, 0], [9, 11, 5, 4, 0, 0],
                [0, 18, 4, 3, 0, 0], [16, 18, 3, 8, 0, 0], [14, 11, 15, 8, 4, 0], [9, 11, 4, 18, 10, 0],
                [0, 4, 15, 12, 16, 0], [18, 14, 11, 4, 8, 5]])
# compositions f21..f28: base functions, scale factors, delta
_CN = np.array([3, 3, 4, 4, 5, 5, 6, 6])
_CF = np.array([[3, 9, 4, 0, 0, 0], [4, 13, 8, 0, 0, 0], [3, 11, 8, 4, 0, 0], [11, 9, 13, 4, 0, 0],
                [4, 17, 11, 10, 3, 0], [16, 8, 13, 3, 4, 0], [18, 4, 8, 0, 9, 16], [11, 13, 10, 3, 17, 16]])
_CS = np.array([[1, 1e-6, 1, 0, 0, 0], [1, 10, 1, 0, 0, 0], [1, 10, 1, 1, 0, 0], [10, 1e-6, 10, 1, 0, 0],
                [10, 1, 10, 1e-6, 1, 0], [5e-4, 1, 10, 1, 10, 0], [10, 10, 2.5, 1e-26, 1e-6, 5e-4],
                [10, 10, 1e-6, 1, 1, 5e-4]])
_CD = np.array([[10., 20, 30, 0, 0, 0], [10, 20, 30, 0, 0, 0], [10, 20, 30, 40, 0, 0], [10, 20, 30, 40, 0, 0],
                [10, 20, 30, 40, 50, 0], [10, 20, 20, 30, 40, 0], [10, 20, 30, 40, 50, 60], [10, 20, 30, 40, 50, 60]])
_SIMPLE = np.array([0, 1, 2, 3, 4, 5, 6, 4, 7, 8])
_C9 = np.array([[4, 5, 6], [4, 7, 8]])


@njit(**J)
def hybrid(h, x, n, Os, M, S, y, z):
    sr(x, n, Os, M, 1.0, True, True, y, z)
    for i in range(n):
        y[i] = z[S[i] - 1]
    f = 0.0
    g = 0
    m = _HN[h]
    for k in range(m):
        w = n - g if k == m - 1 else int(np.ceil(_HP[h, k] * n))
        f += basic(_HF[h, k], y[g:g + w], w, Os, M, False, False, y, z)
        g += w
    return f


@njit(**J)
def compose(x, n, Os, fit, delta, m):
    wm = 0.0
    ws = 0.0
    f = 0.0
    w = np.zeros(6)
    for i in range(m):
        q = 0.0
        for j in range(n):
            t = x[j] - Os[i, j]
            q += t * t
        w[i] = np.sqrt(1.0 / q) * np.exp(-q / 2.0 / n / (delta[i] * delta[i])) if q != 0 else 1e99
        wm = max(wm, w[i])
    if wm == 0:
        w[:m] = 1.0
    for i in range(m):
        ws += w[i]
    for i in range(m):
        f += w[i] / ws * (fit[i] + 100.0 * i)
    return f


@njit(**J)
def cec17(fid, x, n, Os, M, S, y, z):
    """Error f(x) - f* of CEC 2017 function fid (1..30)."""
    if fid <= 10:
        return basic(_SIMPLE[fid - 1], x, n, Os[0], M[0], True, True, y, z)
    if fid <= 20:
        return hybrid(fid - 11, x, n, Os[0], M[0], S[0], y, z)
    fit = np.zeros(6)
    if fid <= 28:
        c = fid - 21
        m = _CN[c]
        for i in range(m):
            fit[i] = _CS[c, i] * basic(_CF[c, i], x, n, Os[i], M[i], True, True, y, z)
        return compose(x, n, Os, fit, _CD[c], m)
    for i in range(3):
        fit[i] = hybrid(_C9[fid - 29, i], x, n, Os[i], M[i], S[i], y, z)
    return compose(x, n, Os, fit, np.array([10.0, 30.0, 50.0]), 3)
