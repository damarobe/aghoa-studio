"""Races on one problem and replications of the study."""
import time

import numpy as np

from . import native, stats, study
from .engine import problems as pr
from .engine.optimizers import AGHOA_OPT, ALGS, finish
from .engine.rng import make_rng, study_seed


def one_run(job, key, suite, fid, d, budget, run, seed=0):
    fn, _, cpp = ALGS[key]
    P = pr.make_problem(suite, fid, d, budget)
    s, g = make_rng(study_seed(cpp, suite, fid, d, run, seed))
    t = time.perf_counter()
    with job.track(P.st):
        fn(P, s, g, AGHOA_OPT)
    dt = time.perf_counter() - t
    return float(P.st[0]), finish(P).copy(), dt, (float(P.st[4] / P.st[1]) if P.st[4] >= 0 else None)


def race(algs, suite, fid, d, budget, runs, seed):
    def target(job):
        n = len(algs) * runs
        E = np.full((len(algs), runs), np.nan)
        job.emit("start", total=n)
        k = 0
        tasks = [(a, r) for r in range(runs) for a in range(len(algs))]
        for (a, r), (e, c, dt, tau) in job.map(lambda q: one_run(job, algs[q[0]], suite, fid, d, budget, q[1], seed), tasks):
            E[a, r] = e
            k += 1
            job.emit("run", alg=algs[a], run=r, error=e, curve=[float(f"{v:.4g}") for v in c[1::2]], seconds=dt, tau=tau,
                     done=k, total=n)
        job.result = dict(rows=[(algs[a], fid, r, E[a, r]) for a in range(len(algs)) for r in range(runs)
                                if np.isfinite(E[a, r])])
        full = np.isfinite(E).all(0)
        if full.sum() >= 2:
            E = E[:, full]
            Z = stats.clean(E)
            T = [stats.mwu(Z[0], Z[a]) for a in range(1, len(algs))]
            q = stats.holm([t[0] for t in T]) if T else []
            job.emit("stats", runs=int(full.sum()), reference=algs[0],
                     rows=[dict(alg=algs[a], mean=Z[a].mean(), median=np.median(Z[a]), sd=Z[a].std(ddof=1), best=Z[a].min(),
                                solved=(Z[a] == 0).mean(),
                                **(dict(p=T[a - 1][0], q=q[a - 1], dir=T[a - 1][1], A=T[a - 1][2]) if a else {}))
                           for a in range(len(algs))])
    return target


def _cell(V, R):
    Vc, Rc = stats.clean(V), stats.clean(R)
    same = np.isclose(Vc, Rc, rtol=1e-6, atol=1e-8)
    p, s, a = stats.mwu(Vc, Rc)
    return dict(identical=int(same.sum()), runs=len(V), p=1.0 if same.all() else p, dir=s,
                median=float(np.median(Vc)), stored=float(np.median(Rc)), mean=float(Vc.mean()), stored_mean=float(Rc.mean()))


def replicate(d, algs, fids, runs, engine):
    def target(job):
        F, al, E0 = study.functions(), study.algs(d), study.errors(d)
        n = len(algs) * len(fids) * runs
        N = np.full((len(algs), len(fids), runs), np.nan)
        ref = np.array([[E0[al.index(a), F.index(f), :runs] for f in fids] for a in algs])
        job.emit("start", total=n)
        if engine == "native":
            job.emit("note", text="Building the C++ engine" if not native.EXE.exists() else "Using the C++ engine")
            native.build()
        k = 0

        def cell(i, j):
            job.emit("cell", alg=algs[i], fid=fids[j], **_cell(N[i, j], ref[i, j]))

        if engine == "native":
            tasks = [(i, j) for j in range(len(fids)) for i in range(len(algs))]
            for (i, j), r in job.map(lambda q: native.run(ALGS[algs[q[0]]][2], 17, d, 10000 * d, runs, fids[q[1]], job), tasks):
                if r is None:
                    break
                N[i, j] = r[0]
                k += runs
                job.emit("progress", done=k, total=n)
                cell(i, j)
        else:
            tasks = [(i, j, r) for j in range(len(fids)) for i in range(len(algs)) for r in range(runs)]
            left = np.full((len(algs), len(fids)), runs)
            for (i, j, r), (e, *_) in job.map(lambda q: one_run(job, algs[q[0]], 17, fids[q[1]], d, 10000 * d, q[2]), tasks):
                N[i, j, r] = e
                k += 1
                left[i, j] -= 1
                job.emit("progress", done=k, total=n)
                if not left[i, j]:
                    cell(i, j)
        job.result = dict(rows=[(algs[i], fids[j], r, N[i, j, r]) for i in range(len(algs)) for j in range(len(fids))
                                for r in range(runs) if np.isfinite(N[i, j, r])])
        ok = np.isfinite(N).all((0, 2))
        if ok.any() and runs >= 2:
            A, B = N[:, ok], ref[:, ok]
            out = dict(functions=[f for f, v in zip(fids, ok) if v], runs=runs)
            if len(algs) > 1:
                out["rank_new"], _ = stats.ranks(A)
                out["rank_stored"], _ = stats.ranks(B)
                out["signs"] = {a: dict(new=stats.compare(A[0], A[i])["raw"], stored=stats.compare(B[0], B[i])["raw"])
                                for i, a in enumerate(algs) if i}
            out["identical"] = float(np.isclose(stats.clean(A), stats.clean(B), rtol=1e-6, atol=1e-8).mean())
            job.emit("stats", algs=algs, **out)
    return target
