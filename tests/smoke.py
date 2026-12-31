"""Starts the server on a free port and calls every part of the API.   python tests/smoke.py"""
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    """The app in a process of its own, with the engine compiled."""

    def __enter__(self):
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.p = subprocess.Popen([sys.executable, str(ROOT / "run.py"), "--no-browser", "--port", str(self.port)], cwd=ROOT)
        try:
            for _ in range(600):
                time.sleep(1)
                if self.p.poll() is not None:
                    raise SystemExit("The server stopped.")
                try:
                    e = self.call("/api/engine")[1]
                except OSError:
                    continue
                if e["error"]:
                    raise SystemExit("The engine failed: " + e["error"])
                if e["ready"]:
                    print(f"engine ready after {e['seconds']:.0f} s", flush=True)
                    return self
            raise SystemExit("The engine was not ready after ten minutes.")
        except BaseException:
            self.p.terminate()
            raise

    def __exit__(self, *_):
        self.p.terminate()
        self.p.wait(20)

    def call(self, path, body=None):
        q = urllib.request.Request(self.url + path, data=None if body is None else json.dumps(body).encode(),
                                   headers={"content-type": "application/json"})
        try:
            with OPEN.open(q, timeout=300) as r:
                raw = r.read()
                return r.status, json.loads(raw) if "json" in r.headers["content-type"] else raw.decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def events(self, job):
        """All events of a job as (name, data)."""
        out, name = [], None
        with OPEN.open(f"{self.url}/api/jobs/{job}/events", timeout=600) as r:
            for line in r:
                line = line.decode().strip()
                if line.startswith("event:"):
                    name = line[7:]
                elif line.startswith("data:"):
                    out.append((name, json.loads(line[6:])))
        return out


def main():
    bad = 0

    def check(name, ok):
        nonlocal bad
        bad += not ok
        print("ok  " if ok else "FAIL", name, flush=True)

    with Server() as s:
        for path in ("/", "/js/app.js", "/css/style.css", "/vendor/plotly.min.js", "/api/meta", "/api/study", "/api/study/10", "/api/study/30",
                     "/api/study/50", "/api/study/10/5", "/api/study/classical", "/api/study/50/csv"):
            check("GET " + path, s.call(path)[0] == 200)
        check("GET /api/study/7 is refused", s.call("/api/study/7")[0] == 404)
        c, r = s.call("/api/simulate", dict(suite=1, fid=3, d=2, budget=4000))
        check("simulate a test function", c == 200 and len(r["frames"]) > 10)
        c, r = s.call("/api/simulate", dict(formula="sum(x**2)", d=3, budget=4000))
        check("simulate a formula", c == 200 and r["best"] < 1e-3)
        check("a formula with code is refused", s.call("/api/simulate", dict(formula="open('x')", d=2))[0] == 422)
        check("sample the contraction law", s.call("/api/theory/contraction", dict(rho=.2))[0] == 200)
        _, r = s.call("/api/race", dict(algs=["aghoa2", "pso"], suite=17, fid=5, d=10, budget=5000, runs=3))
        e = s.events(r["job"])
        check("race", [n for n, _ in e].count("run") == 6 and e[-1][1]["status"] == "done")
        check("race as CSV", s.call(f"/api/jobs/{r['job']}/csv")[1].count("\n") == 7)
        _, r = s.call("/api/replicate", dict(d=10, algs=["lsrtde"], functions=[5], runs=3))
        e = dict(s.events(r["job"]))
        check(f"replicate, {e['cell']['identical']} of 3 runs equal the stored ones", e["end"]["status"] == "done")
        meta = s.call("/api/meta")[1]
        if meta["torch"]:
            _, r = s.call("/api/neural", dict(budget=4000))
            check("neural lab", s.events(r["job"])[-1][1]["status"] == "done")
        else:
            check("neural lab says that PyTorch is missing", s.call("/api/neural", {})[0] == 422)
    print("\nAll checks passed." if not bad else f"\n{bad} checks failed.")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
