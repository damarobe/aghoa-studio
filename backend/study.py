"""Read access to the stored runs of the study."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import stats

DATA = Path(__file__).resolve().parents[1] / "data"


@lru_cache(1)
def _load():
    z = np.load(DATA / "study.npz")
    return {k: z[k] for k in z.files}, json.loads((DATA / "study.json").read_text())


def overview():
    A, M = _load()
    out = dict(M)
    out["solved"] = {}
    for d in M["dims"]:
        E = stats.clean(A[f"err{d}"])
        out["solved"][d] = {a: int((E[i].max(1) == 0).sum()) for i, a in enumerate(M["dims"][d]["algs"])}
    return out


def errors(d):
    return _load()[0][f"err{d}"]


def algs(d):
    return _load()[1]["dims"][str(d)]["algs"]


def functions():
    return _load()[1]["functions"]


@lru_cache(8)
def detail(d):
    A, M = _load()
    E, al, F = A[f"err{d}"], M["dims"][str(d)]["algs"], M["functions"]
    C = {a: stats.compare(E[0], E[i]) for i, a in enumerate(al) if i}
    Z = stats.clean(E)
    out = dict(d=d, algs=al, functions=F, runs=E.shape[2], budget=10000 * d,
               mean=Z.mean(2).tolist(), sd=Z.std(2, ddof=1).tolist(), median=np.median(Z, 2).tolist(),
               best=Z.min(2).tolist(), worst=Z.max(2).tolist(), compare=C,
               ecdf=A[f"ecdf{d}"].round(5).tolist(), tau=A[f"tau{d}"].round(5).tolist())
    if f"pair{d}" in A:
        T = A[f"pair{d}"]
        out["paired"] = dict(tau=T[:, 0].round(5).tolist(), final=T[:, 2].tolist(),
                             hunters=E[al.index("lsrtde")].tolist())
    return out


def function(d, fid):
    A, M = _load()
    j = M["functions"].index(fid)
    return dict(d=d, fid=fid, algs=M["dims"][str(d)]["algs"], errors=stats.clean(A[f"err{d}"][:, j]).tolist(),
                curves=A[f"cur{d}"][:, j].tolist(), tau=A[f"tau{d}"][j].tolist())


def classical():
    A, M = _load()
    E = np.maximum(A["errc"], 0)
    return dict(M["classical"], median=np.median(E, 2).tolist(), solved=(E < 1e-8).mean(2).tolist())


def csv(d):
    A, M = _load()
    E, al, F = stats.clean(A[f"err{d}"]), M["dims"][str(d)]["algs"], M["functions"]
    yield "algorithm,function,run,error\n"
    for i, a in enumerate(al):
        for j, f in enumerate(F):
            yield "".join(f"{a},{f},{r},{v:.10g}\n" for r, v in enumerate(E[i, j]))
