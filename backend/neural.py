"""Neural lab: trains one small PyTorch network with AGHOA-II and with Adam. Not part of the study."""
import math

import numpy as np

from .engine.batch import BatchRun, Stop


def available():
    try:
        import torch
        return torch.__version__
    except Exception:
        return None


def data(kind, n, noise, seed):
    r = np.random.default_rng(seed)
    y = np.arange(n) % 2
    u = r.random(n)
    if kind == "moons":
        t = np.pi * u
        X = np.column_stack([np.cos(t) - 0.5, np.sin(t) - 0.25])
        X[y == 1] = -X[y == 1]
        X[:, 0] += np.where(y == 1, 0.5, -0.5) * 0.9
        X[:, 1] += np.where(y == 1, 0.1, -0.1)
    elif kind == "rings":
        t = 2 * np.pi * u
        X = np.column_stack([np.cos(t), np.sin(t)]) * np.where(y == 1, 1.4, 0.6)[:, None]
    else:
        t = 0.6 + 2.6 * np.sqrt(u) * np.pi * 0.62
        X = np.column_stack([np.cos(t), np.sin(t)]) * (t / 3.6)[:, None] * 1.0
        X[y == 1] *= -1
        X *= 1.1
    return (X + r.normal(0, noise, X.shape)).astype(np.float32), y.astype(np.float32)


def train(kind="spirals", hidden=8, activation="tanh", budget=40000, noise=0.05, seed=1, lr=0.02):
    def target(job):
        import torch
        torch.set_num_threads(1)          # the network is tiny; more threads only add overhead
        X, y = map(torch.from_numpy, data(kind, 200, noise, seed))
        Xt, yt = map(torch.from_numpy, data(kind, 400, noise, seed + 1000))
        h = hidden
        dim = 2 * h + h + h + 1
        gx = torch.linspace(-2, 2, 56)
        G = torch.stack(torch.meshgrid(gx, gx, indexing="xy"), -1).reshape(-1, 2)
        act = {"tanh": torch.tanh, "relu": torch.relu, "step": lambda v: torch.sign(v)}[activation]

        def net(W, Z):
            """W: (p, dim) flat weights. Returns logits (p, n)."""
            p = W.shape[0]
            A, b = W[:, :2 * h].reshape(p, h, 2), W[:, 2 * h:3 * h]
            v, c = W[:, 3 * h:4 * h], W[:, 4 * h:]
            H = act(torch.einsum("phk,nk->pnh", A, Z) + b[:, None])
            return torch.einsum("pnh,ph->pn", H, v) + c

        def loss(W, Z=X, t=y):
            q = net(W, Z)
            return torch.nn.functional.binary_cross_entropy_with_logits(q, t.expand_as(q), reduction="none").mean(1) \
                + 1e-4 * (W ** 2).mean(1)

        @torch.no_grad()
        def report(who, fe, w, **k):
            w = w[None]
            acc = lambda Z, t: float(((net(w, Z)[0] > 0) == (t > .5)).float().mean())
            job.emit("step", who=who, fe=int(fe), loss=float(loss(w)[0]), train=acc(X, y), test=acc(Xt, yt),
                     grid=[round(float(v), 2) for v in torch.sigmoid(net(w, G)[0])], **k)

        job.emit("start", dim=dim, points=[[round(float(a), 3), round(float(b), 3), int(c)] for (a, b), c in zip(X, y)])
        marks = np.unique(np.geomspace(max(50, budget / 200), budget, 40).astype(int))

        state = dict(i=0)

        def f(P):
            if job.cancelled.is_set():
                raise Stop
            with torch.no_grad():
                return loss(torch.from_numpy(P.astype(np.float32))).numpy().astype(float)

        def cb(run, phase, info):
            if state["i"] < len(marks) and run.fe >= marks[state["i"]]:
                while state["i"] < len(marks) and run.fe >= marks[state["i"]]:
                    state["i"] += 1
                report("aghoa2", run.fe, torch.from_numpy(run.xb.astype(np.float32)), phase=phase)

        run = BatchRun(f, np.full(dim, -12.0), np.full(dim, 12.0), budget, seed, n0=6.0, on_generation=cb)
        run.run()
        if not job.cancelled.is_set():
            report("aghoa2", run.fe, torch.from_numpy(run.xb.astype(np.float32)), phase="end",
                   tau=None if run.tau is None else run.tau / budget)

        # Adam: one step costs two evaluations (forward and backward pass)
        torch.manual_seed(seed)
        w = (torch.randn(1, dim) * 0.7).requires_grad_()
        opt = torch.optim.Adam([w], lr=lr)
        steps = budget // 2
        i = 0
        report("adam", 0, w.detach()[0])
        for k in range(1, steps + 1):
            opt.param_groups[0]['lr'] = lr * (0.05 + 0.475 * (1 + math.cos(math.pi * k / steps)))
            opt.zero_grad()
            loss(w).sum().backward()
            opt.step()
            if i < len(marks) and 2 * k >= marks[i]:
                while i < len(marks) and 2 * k >= marks[i]:
                    i += 1
                report("adam", 2 * k, w.detach()[0])
                if job.cancelled.is_set():
                    return
        if i < len(marks):
            report("adam", budget, w.detach()[0])
    return target
