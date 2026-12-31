"""The study's statistics: Mann-Whitney tests with Holm's correction, effect sizes, ranks and ECDFs."""
import numpy as np
from scipy import stats

TARGETS = 10 ** np.linspace(2, -8, 51)


def clean(e):
    """CEC rule: errors below 1e-8 are zero. Differences below 1e-8 count as ties."""
    e = np.asarray(e, float)
    return np.round(np.where(e < 1e-8, 0.0, e), 8)


def mwu(x, y):
    """Two-sided p, direction (+1: x is smaller) and Vargha-Delaney A = P(x<y) + P(x=y)/2."""
    if np.ptp(np.r_[x, y]) == 0:
        return 1.0, 0, 0.5
    r = stats.mannwhitneyu(x, y, alternative="two-sided")
    a = 1 - r.statistic / (len(x) * len(y))
    return float(r.pvalue), int(np.sign(a - 0.5)), float(a)


def holm(p):
    p = np.asarray(p)
    o = np.argsort(p)
    q = np.empty(len(p))
    m = 0.0
    for i, k in enumerate(o):
        m = max(m, (len(p) - i) * p[k])
        q[k] = min(1.0, m)
    return q


def compare(A, B):
    """A, B: errors (functions, runs). Per function p, corrected p, direction, effect size; and win/tie/loss counts."""
    t = [mwu(clean(x), clean(y)) for x, y in zip(A, B)]
    p = np.array([v[0] for v in t])
    q = holm(p)
    s = np.array([v[1] for v in t])

    def count(v):
        return [int(((v < .05) & (s > 0)).sum()), int((~((v < .05) & (s != 0))).sum()), int(((v < .05) & (s < 0)).sum())]
    return dict(p=p.tolist(), q=q.tolist(), dir=s.tolist(), A=[v[2] for v in t], raw=count(p), holm=count(q))


def ranks(E):
    """E: errors (algorithms, functions, runs). Mean rank by mean error, and the Friedman test."""
    M = np.array([[clean(E[a, f]).mean() for a in range(E.shape[0])] for f in range(E.shape[1])]).round(8)
    R = np.array([stats.rankdata(r) for r in M])
    fr = None
    if E.shape[0] >= 3 and E.shape[1] >= 3 and np.ptp(R) > 0:
        v = stats.friedmanchisquare(*R.T)
        fr = [float(v.statistic), float(v.pvalue)]
    return R.mean(0).round(3).tolist(), fr
