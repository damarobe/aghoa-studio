"""Reruns the study's cases on the Python engine and compares them with the stored C++ runs.

    python tests/verify_port.py --d 10 --runs 51 --algs aghoa2,lshade
Prints, per algorithm, how many runs agree and on how many functions the two samples differ (Mann-Whitney, 5 %).
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.engine import problems as pr  # noqa: E402
from backend.engine.optimizers import AGHOA_OPT, ALGS  # noqa: E402
from backend.engine.rng import make_rng, study_seed  # noqa: E402
from backend.stats import clean, mwu  # noqa: E402
import json  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--d", type=int, default=10)
ap.add_argument("--runs", type=int, default=51)
ap.add_argument("--algs", default="")
ap.add_argument("--threads", type=int, default=2)
a = ap.parse_args()
D = np.load(ROOT / "data/study.npz")
M = json.loads((ROOT / "data/study.json").read_text())
algs, F = M["dims"][str(a.d)]["algs"], M["functions"]
E = D[f"err{a.d}"]


def one(key, f, r):
    fn, _, cpp = ALGS[key]
    P = pr.make_problem(17, f, a.d, 10000 * a.d)
    s, g = make_rng(study_seed(cpp, 17, f, a.d, r))
    fn(P, s, g, AGHOA_OPT)
    return P.st[0]


with ThreadPoolExecutor(a.threads) as ex:
    for key in (a.algs.split(",") if a.algs else algs):
        t = time.time()
        one(key, F[0], 0)
        V = np.array(list(ex.map(lambda q: one(key, *q), [(f, r) for f in F for r in range(a.runs)]))).reshape(len(F), -1)
        R = E[algs.index(key)][:, :a.runs]
        V, R = clean(V), clean(R)            # the study's rule: below 1e-8 is zero, eight decimals
        same = np.isclose(V, R, rtol=1e-6, atol=1e-8).mean()
        p = [1.0 if np.array_equal(x, y) else mwu(x, y)[0] for x, y in zip(V, R)]
        bad = [(F[i], round(float(q), 4)) for i, q in enumerate(p) if q < 0.05]
        print(f"{key:8s} identical {same:6.1%}  functions with p<0.05: {len(bad)}/{len(F)} {bad}  {time.time() - t:.0f}s", flush=True)
