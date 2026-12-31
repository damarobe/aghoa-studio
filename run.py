"""Starts AGHOA Studio and opens it in the browser.   python run.py [--port 8017] [--host 127.0.0.1] [--no-browser]"""
import argparse
import importlib.util
import socket
import sys
import threading
import time
import webbrowser


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--host", default="127.0.0.1")
    a.add_argument("--port", type=int, default=8017)
    a.add_argument("--no-browser", action="store_true")
    a = a.parse_args()
    need = ["fastapi", "uvicorn", "numpy", "scipy", "numba"]
    missing = [m for m in need if importlib.util.find_spec(m) is None]
    if missing:
        sys.exit("Missing packages: " + ", ".join(missing) + "\nInstall them with:  python -m pip install -r requirements-core.txt")
    import uvicorn
    port = a.port
    for port in range(a.port, a.port + 20):
        with socket.socket() as s:
            if s.connect_ex((a.host, port)):
                break
    url = f"http://{'localhost' if a.host in ('127.0.0.1', '0.0.0.0') else a.host}:{port}"
    print(f"\n  AGHOA Studio runs at {url}\n  Stop it with Ctrl+C. The first start compiles the engine and takes one to two minutes.\n")

    def opener():
        for _ in range(200):
            with socket.socket() as s:
                if not s.connect_ex((a.host if a.host != "0.0.0.0" else "127.0.0.1", port)):
                    webbrowser.open(url)
                    return
            time.sleep(0.1)
    if not a.no_browser:
        threading.Thread(target=opener, daemon=True).start()
    uvicorn.run("backend.app:app", host=a.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
