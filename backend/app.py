"""AGHOA Studio: REST API and static frontend."""
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import experiments, jobs, native, neural, study
from .engine import problems as pr
from .engine.formula import FormulaError
from .engine.optimizers import AGHOA_OPT, ALGS
from .engine.rng import make_rng
from .engine.simulate import simulate

FRONT = Path(__file__).resolve().parents[1] / "frontend"
WARM = dict(done=0, total=len(ALGS) + 1, ready=False, seconds=0.0, error=None)


def warm_up():
    """Compile every kernel once. The results are cached on disk, so only the first start is slow."""
    t = time.time()
    try:
        simulate(0, 3, 2, 1500, "aghoa2", 1, {})
        WARM["done"] = 1
        for k in ALGS:
            P = pr.make_problem(17, 5, 10, 2500)
            s, g = make_rng(1)
            ALGS[k][0](P, s, g, AGHOA_OPT)
            WARM["done"] += 1
        WARM["ready"] = True
    except Exception as err:
        WARM["error"] = str(err)
    WARM["seconds"] = time.time() - t


@asynccontextmanager
async def lifespan(_):
    threading.Thread(target=warm_up, daemon=True).start()
    yield
    for j in jobs.JOBS.values():
        j.cancel()


app = FastAPI(title="AGHOA Studio", version="1.0.1", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2000, compresslevel=4)


def reply(o):
    return JSONResponse(jobs.safe(o))


def check_problem(suite, fid, d):
    for s in pr.catalogue():
        if s["suite"] == suite:
            if d not in s["dims"]:
                raise HTTPException(422, f"{s['name']} is defined here for d = {', '.join(map(str, s['dims']))}.")
            for f in s["functions"]:
                if f["id"] == fid:
                    if d == 2 and not f["d2"]:
                        raise HTTPException(422, f"{f['name']} is not defined for d = 2.")
                    return
    raise HTTPException(422, "Unknown test problem.")


@app.get("/api/meta")
def meta():
    return reply(dict(catalogue=pr.catalogue(), algorithms={k: v[1] for k, v in ALGS.items()}, engine=WARM,
                      workers=jobs.WORKERS, cores=os.cpu_count(), torch=neural.available(), native=native.status()))


@app.get("/api/engine")
def engine():
    return WARM


class Sim(BaseModel):
    suite: int = 1
    fid: int = 3
    d: int = Field(2, ge=2, le=50)
    budget: int = Field(8000, ge=200, le=600_000)
    method: Literal["aghoa2", "aghoa2c", "lsrtde", "ipop"] = "aghoa2"
    seed: int = Field(1, ge=0, le=2 ** 31)
    study_run: int | None = Field(None, ge=0, le=50)
    n0: float = Field(20, ge=4, le=40)
    lam1: float = Field(10, ge=1, le=40)
    formula: str | None = None
    lo: float = -5
    hi: float = 5


@app.post("/api/simulate")
def api_simulate(q: Sim):
    if q.formula:
        if not q.hi > q.lo:
            raise HTTPException(422, "The upper bound must be above the lower bound.")
        if q.budget > 200_000:
            raise HTTPException(422, "A formula run is limited to 200,000 evaluations.")
    else:
        check_problem(q.suite, q.fid, q.d)
    try:
        return reply(simulate(q.suite, q.fid, q.d, q.budget, q.method, q.seed, dict(n0=q.n0, lam1=q.lam1), q.formula or None,
                              (q.lo, q.hi), q.study_run))
    except (FormulaError, ValueError) as err:
        raise HTTPException(422, str(err)) from err


class Contraction(BaseModel):
    rho: float = Field(0.2, ge=0, le=1)
    F: float = Field(0.6, ge=0, le=1)
    N: int = Field(200, ge=10, le=2000)
    d: int = Field(10, ge=1, le=50)


@app.post("/api/theory/contraction")
def contraction(q: Contraction):
    """Draws raiders, elite marks and mutants and measures the variance ratio of the contraction law."""
    r = np.random.default_rng(7)
    out = []
    for F in np.linspace(0, 1, 21):
        v = []
        for _ in range(12):
            X, T = r.normal(size=(q.N, q.d)), r.normal(size=(q.N, q.d))
            E = np.sqrt(q.rho) * r.normal(size=(q.N, q.d))
            i = r.integers(q.N, size=(3, 4 * q.N))
            c = r.integers(q.N, size=4 * q.N)
            V = X[c] + F * (E[i[0]] - X[c]) + F * (X[i[1]] - T[i[2]])
            v.append(V.var(0).sum() / X.var(0).sum())
        out.append([float(F), float(np.mean(v)), float(np.std(v))])
    return dict(points=out)


class Race(BaseModel):
    algs: list[str]
    suite: int = 17
    fid: int = 10
    d: int = 10
    budget: int = Field(100_000, ge=1000, le=500_000)
    runs: int = Field(15, ge=1, le=51)
    seed: int = Field(0, ge=0, le=10_000)


def known(algs, pool):
    a = list(dict.fromkeys(algs))
    if not a or any(k not in pool for k in a):
        raise HTTPException(422, "Choose at least one method from the list.")
    return a


@app.post("/api/race")
def api_race(q: Race):
    check_problem(q.suite, q.fid, q.d)
    return dict(job=jobs.Job("race", experiments.race(known(q.algs, ALGS), q.suite, q.fid, q.d, q.budget, q.runs, q.seed)).id)


class Replicate(BaseModel):
    d: Literal[10, 30, 50] = 10
    algs: list[str]
    functions: list[int]
    runs: int = Field(5, ge=1, le=51)
    engine: Literal["python", "native"] = "python"


@app.post("/api/replicate")
def api_replicate(q: Replicate):
    algs = known(q.algs, study.algs(q.d))
    f = [k for k in study.functions() if k in q.functions]
    if not f:
        raise HTTPException(422, "Choose at least one function.")
    top = study.errors(q.d).shape[2]
    if q.runs > top:
        raise HTTPException(422, f"The study has {top} runs per function at d = {q.d}.")
    if q.engine == "native" and not native.status()["compiler"] and not native.status()["built"]:
        raise HTTPException(422, "No C++ compiler was found. Install g++ or clang++, or use the Python engine.")
    return dict(job=jobs.Job("replicate", experiments.replicate(q.d, algs, f, q.runs, q.engine)).id)


class Neural(BaseModel):
    kind: Literal["spirals", "moons", "rings"] = "spirals"
    hidden: int = Field(8, ge=2, le=16)
    activation: Literal["tanh", "relu", "step"] = "tanh"
    budget: int = Field(40_000, ge=4000, le=200_000)
    noise: float = Field(0.05, ge=0, le=0.4)
    seed: int = Field(1, ge=0, le=10_000)
    lr: float = Field(0.02, gt=0, le=1)


@app.post("/api/neural")
def api_neural(q: Neural):
    if not neural.available():
        raise HTTPException(422, "PyTorch is not installed. Run: pip install torch")
    return dict(job=jobs.Job("neural", neural.train(**q.model_dump())).id)


def job(i):
    if i not in jobs.JOBS:
        raise HTTPException(404, "This job no longer exists.")
    return jobs.JOBS[i]


@app.get("/api/jobs/{i}/events")
async def events(i: str):
    return StreamingResponse(job(i).stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.delete("/api/jobs/{i}")
def cancel(i: str):
    job(i).cancel()
    return dict(ok=True)


def csv_reply(it, name):
    return StreamingResponse(it, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/jobs/{i}/csv")
def job_csv(i: str):
    rows = job(i).result.get("rows")
    if not rows:
        raise HTTPException(404, "This job has no finished runs yet.")
    return csv_reply(iter(["algorithm,function,run,error\n"] + [f"{a},{f},{r},{e:.17g}\n" for a, f, r, e in rows]), f"{i}.csv")


@app.get("/api/study")
def api_study():
    return reply(study.overview())


@app.get("/api/study/classical")
def api_classical():
    return reply(study.classical())


def dim(d):
    if d not in (10, 30, 50):
        raise HTTPException(404, "The study has d = 10, 30 and 50.")
    return d


@app.get("/api/study/{d}")
def api_detail(d: int):
    return reply(study.detail(dim(d)))


@app.get("/api/study/{d}/csv")
def api_csv(d: int):
    return csv_reply(study.csv(dim(d)), f"cec2017_d{d}_errors.csv")


@app.get("/api/study/{d}/{fid}")
def api_function(d: int, fid: int):
    if fid not in study.functions():
        raise HTTPException(404, "The study has f1 and f3 to f30.")
    return reply(study.function(dim(d), fid))


@app.middleware("http")
async def no_cache(request, call_next):
    r = await call_next(request)
    if not request.url.path.startswith(("/vendor", "/fonts")):
        r.headers["Cache-Control"] = "no-cache"
    return r


app.mount("/", StaticFiles(directory=FRONT, html=True), name="frontend")
