"""Quick self-check of the engine:  python tests/check.py"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import study  # noqa: E402
from backend.engine import problems as pr  # noqa: E402
from backend.engine.batch import BatchRun  # noqa: E402
from backend.engine.formula import FormulaError, compile_formula  # noqa: E402
from backend.engine.optimizers import AGHOA_OPT, ALGS  # noqa: E402
from backend.engine.rng import make_rng, study_seed  # noqa: E402
from backend.engine.simulate import simulate  # noqa: E402
from backend.stats import clean, mwu  # noqa: E402

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", name)


def direct(key, fid, d, run):
    P = pr.make_problem(17, fid, d, 10000 * d)
    s, g = make_rng(study_seed(ALGS[key][2], 17, fid, d, run))
    ALGS[key][0](P, s, g, AGHOA_OPT)
    return P.st[0]


for s in pr.catalogue():
    for d in s["dims"]:
        v = []
        for f in s["functions"]:
            if d == 2 and not f["d2"]:
                continue
            P = pr.make_problem(s["suite"], f["id"], d, 10)
            v.append(abs(pr.raw_many(P, pr.optimum(s["suite"], f["id"], d)[None].copy())[0]))
        check(f"{s['name']}, d = {d}: the error is zero at the optimum of {len(v)} functions (largest {max(v):.1e})", max(v) < 1e-7)

for key in ("aghoa2", "aghoa2c", "lsrtde"):
    for fid in (5, 20):
        a, b = direct(key, fid, 10, 3), simulate(17, fid, 10, 100000, key, 0, {}, study_run=3)["best"]
        check(f"{ALGS[key][1]} on f{fid}: the animated run ends at the value of the benchmark run", a == b)

E, F, al = study.errors(10), study.functions(), study.algs(10)
for key in ("lsrtde", "gwo"):
    v, w = np.array([direct(key, 10, 10, r) for r in range(12)]), E[al.index(key), F.index(10)]
    same, p = int(np.isclose(v, w[:12], rtol=1e-6).sum()), mwu(clean(v), clean(w))[0]
    # other processors and math libraries round differently, so only the distribution has to agree
    check(f"{ALGS[key][1]} on f10: {same} of 12 runs equal the stored runs, p = {p:.2g} against all 51", p > 1e-3)

r = BatchRun(compile_formula("sum((x-1)**2)", 5), [-5] * 5, [5] * 5, 20000, 1)
r.run()
check(f"formula engine finds the minimum of a shifted sphere ({r.best:.1e})", r.best < 1e-12)
for text in ("__import__('os').getcwd()", "x.__class__", "open('a')", "(lambda: 1)()", "x**2"):
    try:
        compile_formula(text, 3)
        check(f"formula {text!r} is refused", False)
    except FormulaError:
        check(f"formula {text!r} is refused", True)
print("\nAll checks passed." if not bad else f"\n{bad} checks failed.")
sys.exit(bool(bad))
