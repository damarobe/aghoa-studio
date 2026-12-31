"""Optional C++ engine: the program that produced the stored runs. Needs g++ or clang++."""
import os
import platform
import shutil
import subprocess
import threading
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC, BUILD = ROOT / "native", ROOT / "native" / "build"
EXE = BUILD / ("aghoa.exe" if os.name == "nt" else "aghoa")
_lock = threading.Lock()


def compiler():
    return next((c for c in (os.environ.get("CXX"), "g++", "clang++") if c and shutil.which(c)), None)


def status():
    return dict(compiler=compiler(), built=EXE.exists())


def build():
    with _lock:
        if EXE.exists():
            return
        cxx = compiler()
        if not cxx:
            raise RuntimeError("No C++ compiler was found. Install g++ or clang++, or use the Python engine.")
        BUILD.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(ROOT / "data" / "cec2017_input.zip") as z:
            z.extractall(BUILD / "input_data")
        flags = ["-O3", "-std=c++17", "-w"] + ([] if platform.system() == "Darwin" else ["-march=native"])
        r = subprocess.run([cxx, *flags, str(SRC / "main.cpp"), "-o", str(EXE)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("The C++ build failed: " + r.stderr[-600:])


def run(cpp_name, suite, d, budget, runs, fid, job):
    """All runs of one algorithm on one function. Returns (errors, curves)."""
    out = BUILD / f"{job.id}_{cpp_name.replace(':', '_')}_{d}_{fid}.bin"
    p = subprocess.Popen([str(EXE), str(suite), str(d), str(budget), str(runs), str(fid), cpp_name, str(out)], cwd=BUILD)
    try:
        while True:
            try:
                p.wait(0.2)
                break
            except subprocess.TimeoutExpired:
                if job.cancelled.is_set():
                    p.kill()
                    p.wait()
                    return None
        if p.returncode:
            raise RuntimeError(f"The C++ engine stopped with code {p.returncode}.")
        Z = np.fromfile(out).reshape(-1, 204)
        return Z[:, 2], Z[:, 4:], Z[:, 3]
    finally:
        for q in (out, out.with_name(out.name + ".tau")):
            q.unlink(missing_ok=True)
