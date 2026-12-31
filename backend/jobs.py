"""Background jobs with progress events. Compiled runs release the GIL, so threads use all cores."""
import asyncio
import itertools
import json
import math
import os
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

WORKERS = max(1, int(os.environ.get("AGHOA_WORKERS", 0)) or (os.cpu_count() or 2) - 1 or 1)
_pool = ThreadPoolExecutor(WORKERS, thread_name_prefix="run")
_ids = itertools.count(1)
JOBS = {}


def safe(o):
    """JSON without NaN or infinity."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if hasattr(o, "item"):
        return safe(o.item())
    return o


class Job:
    def __init__(self, kind, target):
        self.id = f"{kind}-{next(_ids)}"
        self.kind, self.status, self.events = kind, "running", []
        self.cancelled = threading.Event()
        self.live = set()          # problems being solved now; setting st[6] stops them
        self.lock = threading.Lock()
        self.result = {}
        self.t0 = time.time()
        JOBS[self.id] = self
        for k in list(JOBS)[:-20]:
            if JOBS[k].status != "running":
                del JOBS[k]
        threading.Thread(target=self._go, args=(target,), daemon=True).start()

    def _go(self, target):
        try:
            target(self)
            self.status = "stopped" if self.cancelled.is_set() else "done"
            self.emit("end", status=self.status, seconds=time.time() - self.t0)
        except Exception as err:
            traceback.print_exc()
            self.status = "failed"
            self.emit("end", status="failed", message=str(err))

    def emit(self, event, **data):
        self.events.append((event, json.dumps(safe(data), separators=(",", ":"))))

    def cancel(self):
        self.cancelled.set()
        with self.lock:
            for P in self.live:
                P[6] = 1.0

    def map(self, fn, tasks):
        """Yields (task, result) as they finish; stops when the job is cancelled."""
        todo = {}
        tasks = iter(tasks)
        while True:
            while len(todo) < 2 * WORKERS and not self.cancelled.is_set():
                t = next(tasks, None)
                if t is None:
                    break
                todo[_pool.submit(fn, t)] = t
            if not todo:
                return
            f = next(as_completed(todo))
            t = todo.pop(f)
            r = f.result()
            if self.cancelled.is_set():
                for q in todo:
                    q.cancel()
                return
            yield t, r

    class _Track:
        def __init__(self, job, st):
            self.job, self.st = job, st

        def __enter__(self):
            with self.job.lock:
                self.job.live.add(self)

        def __setitem__(self, k, v):
            self.st[k] = v

        def __exit__(self, *_):
            with self.job.lock:
                self.job.live.discard(self)

    def track(self, st):
        return Job._Track(self, st)

    async def stream(self):
        i = 0
        while True:
            while i < len(self.events):
                e, d = self.events[i]
                i += 1
                yield f"event: {e}\ndata: {d}\n\n"
                if e == "end":
                    return
            await asyncio.sleep(0.08)
