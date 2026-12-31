"""xoshiro256++ generator, identical to the one in the C++ study code.

State is a pair of arrays so that it can be passed through compiled code:
s  uint64[4]  generator state
g  float64[2] cached second normal deviate (flag, value)
"""
import numpy as np
from numba import njit

M64 = (1 << 64) - 1
_U53 = 1.0 / 9007199254740992.0


def _splitmix(x):
    x = (x + 0x9E3779B97F4A7C15) & M64
    z = x
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
    return x, z ^ (z >> 31)


def make_rng(seed):
    seed = int(seed) & M64
    s = np.zeros(4, np.uint64)
    for i in range(4):
        seed, v = _splitmix(seed)
        s[i] = np.uint64(v)
    return s, np.zeros(2)


def study_seed(alg, suite, fid, d, run, extra=0, paired=False):
    """Seed used by the study for a given run (C++ main.cpp)."""
    h = 1469598103934665603
    for ch in ("lsrtde" if paired else alg).encode():
        h = ((h ^ ch) * 1099511628211) & M64
    k = ((suite * 1000003 + fid * 10007 + d * 101) * 0x9E3779B97F4A7C15) & M64
    return ((h ^ k) + run * 7919 + extra * 1000000007) & M64


@njit(cache=True, nogil=True, inline="always")
def _rotl(x, k):
    return (x << np.uint64(k)) | (x >> np.uint64(64 - k))


@njit(cache=True, nogil=True)
def rnext(s):
    r = _rotl(s[0] + s[3], 23) + s[0]
    t = s[1] << np.uint64(17)
    s[2] ^= s[0]
    s[3] ^= s[1]
    s[1] ^= s[2]
    s[0] ^= s[3]
    s[2] ^= t
    s[3] = _rotl(s[3], 45)
    return r


@njit(cache=True, nogil=True)
def ru(s):
    return float(rnext(s) >> np.uint64(11)) * _U53


@njit(cache=True, nogil=True)
def rab(s, a, b):
    return a + (b - a) * ru(s)


@njit(cache=True, nogil=True)
def ri(s, n):
    """Integer in [0, n): high word of the 128-bit product, as in the C++ code."""
    x = rnext(s)
    m = np.uint64(n)
    lo = (x & np.uint64(0xFFFFFFFF)) * m
    hi = (x >> np.uint64(32)) * m + (lo >> np.uint64(32))
    return np.int64(hi >> np.uint64(32))


@njit(cache=True, nogil=True)
def rn(s, g):
    if g[0] != 0.0:
        g[0] = 0.0
        return g[1]
    while True:
        a = 2 * ru(s) - 1
        b = 2 * ru(s) - 1
        r = a * a + b * b
        if 0.0 < r < 1.0:
            break
    r = np.sqrt(-2 * np.log(r) / r)
    g[1] = b * r
    g[0] = 1.0
    return a * r


@njit(cache=True, nogil=True)
def rcauchy(s, m, sc):
    return m + sc * np.tan(np.pi * (ru(s) - 0.5))
