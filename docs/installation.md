# Installation

## Requirements

| | |
|---|---|
| Python | 3.10 or newer |
| Packages | FastAPI, Uvicorn, NumPy, SciPy, Numba; PyTorch for the Neural lab |
| Browser | WebGL 2 |
| Optional | `g++` or `clang++` for the C++ engine on the Replicate page |

## With the start scripts

`start.bat` (Windows) and `start.sh` (macOS, Linux) create `.venv`, install `requirements.txt` on the first start and run the app. On Linux, `python3 -m venv` may need a system package; on Debian and Ubuntu it is `python3-venv`.

## By hand

```sh
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt      # or requirements-core.txt for a start without PyTorch
python run.py
```

On Linux, `pip` installs a PyTorch build with GPU libraries, which is several gigabytes large. The Neural lab runs on the processor, so the smaller build is enough. Install it first:

```sh
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

## Options

| Option | Meaning |
|---|---|
| `--port 9000` | first port to try; the app takes the next free one (default 8017) |
| `--host 0.0.0.0` | accept connections from other computers. The app has no login, so do this only in a network you trust. |
| `--no-browser` | do not open the browser |
| `AGHOA_WORKERS=4` | environment variable: number of runs at the same time (default: cores minus one) |

## Problems

**The header stays at "Compiling the engine".** The first start takes one to two minutes, longer on slow computers. Numba stores the result in `backend/engine/__pycache__`. If that folder is read-only, every start compiles again; set `NUMBA_CACHE_DIR` to a folder you can write to.

**No matching distribution found for numba.** Numba usually needs some time to support a new Python version. Use the previous Python version.

**"This browser has WebGL 2 switched off".** Turn on hardware acceleration in the browser settings. All other parts of the page still work.

**The Neural lab button is greyed out.** PyTorch is missing. Run `pip install torch` in the same environment and restart the app.

**The C++ engine is not offered.** No compiler was found. Install `g++` (Debian, Ubuntu: `sudo apt install g++`) or the Xcode command line tools (macOS: `xcode-select --install`), or set `CXX` to your compiler. The app builds the engine on first use.

**`./start.sh`: permission denied.** Run `chmod +x start.sh` or `sh start.sh`.
