#!/usr/bin/env python3
"""LUNA-OPS launcher for Linux, macOS and Windows. Standard library only.

    python run.py                 set up on first use, serve on localhost, open the browser
    python run.py --port 9000     choose the port
    python run.py --no-browser    do not open a browser
    python run.py --setup-only    create .venv, install requirements, fetch data
    python run.py --test          install test requirements and run pytest
    python run.py --stop          stop a server started by this script

Everything is installed into .venv inside this folder.
"""
import argparse
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOGS = ROOT / "logs"
STATE = LOGS / "server.json"
MIN_PY = (3, 10)


def say(msg):
    print("[luna-ops] " + msg, flush=True)


def die(msg):
    sys.exit("[luna-ops] ERROR: " + msg)


def use_newer_python():
    """Re-run under a newer interpreter if this one is too old (e.g. macOS system Python)."""
    if sys.version_info >= MIN_PY:
        return
    for minor in (13, 12, 11, 10, 14):
        exe = shutil.which("python3.%d" % minor)
        if exe:
            sys.exit(subprocess.call([exe, str(ROOT / "run.py")] + sys.argv[1:]))
    die("Python 3.10 or newer is required (this is %s). Install it from https://www.python.org/downloads/"
        % sys.version.split()[0])


def works(exe):
    try:
        return subprocess.call([str(exe), "-c", "import sys; sys.exit(sys.version_info < (3, 10))"]) == 0
    except OSError:
        return False


def ensure_venv():
    if PY.exists() and works(PY):
        return
    if VENV.exists():
        say("existing .venv is not usable on this machine; recreating it")
        shutil.rmtree(str(VENV))
    say("creating .venv with Python %s" % sys.version.split()[0])
    if subprocess.call([sys.executable, "-m", "venv", str(VENV)]) == 0:
        return
    shutil.rmtree(str(VENV), ignore_errors=True)  # a half-made venv has no pip
    if shutil.which("uv") and subprocess.call(["uv", "venv", "--seed", "-p", sys.executable, str(VENV)]) == 0:
        return
    die("could not create a virtual environment. On Debian/Ubuntu: sudo apt install python3-venv")


def installer():
    quiet = subprocess.DEVNULL
    if subprocess.call([str(PY), "-m", "pip", "--version"], stdout=quiet, stderr=quiet) == 0:
        return [str(PY), "-m", "pip", "install", "--disable-pip-version-check"]
    if shutil.which("uv"):
        return ["uv", "pip", "install", "--python", str(PY)]
    if subprocess.call([str(PY), "-m", "ensurepip"]) == 0:
        return [str(PY), "-m", "pip", "install", "--disable-pip-version-check"]
    die("pip is missing from .venv; delete the .venv folder and run again")


def ensure_requirements(name):
    files = ["requirements.txt", "requirements.lock.txt"] + ([name] if name != "requirements.txt" else [])
    digest = hashlib.sha256(b"".join((ROOT / f).read_bytes().replace(b"\r\n", b"\n") for f in files)).hexdigest()
    stamp = VENV / (".installed-" + name)
    if stamp.exists() and stamp.read_text(encoding="utf-8") == digest:
        return
    say("installing %s (first run takes a few minutes)" % name)
    cmd = installer() + ["-r", str(ROOT / name), "-c", str(ROOT / "requirements.lock.txt")]
    if subprocess.call(cmd, cwd=str(ROOT)) != 0:
        die("package installation failed (see the messages above; check your internet connection)")
    stamp.write_text(digest, encoding="utf-8")


def child_env():
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"  # Windows would otherwise read the project's UTF-8 files as cp1252
    env["PYTHONPATH"] = str(ROOT / "src")
    env["MPLCONFIGDIR"] = str(ROOT / ".cache" / "mpl")
    return env


def ensure_data():
    rover = ROOT / "data" / "raw" / "rover" / "ephem"
    needed = [rover / "de421.bsp", rover / "moon_pa_de421_1900-2050.bpc", rover / "moon_080317.tf",
              ROOT / "data" / "processed" / "rover" / "terrain_site01_50m.npz",
              ROOT / "data" / "raw" / "orbit" / "active.csv"]
    if all(p.exists() for p in needed):
        return
    say("fetching missing data")
    if subprocess.call([str(PY), str(ROOT / "scripts" / "fetch_data.py"), "--runtime"], env=child_env()) != 0:
        die("data download failed; run again when online")


def port_free(port):
    with socket.socket() as s:
        if os.name != "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def responds(port):
    from urllib.request import ProxyHandler, build_opener
    try:
        with build_opener(ProxyHandler({})).open("http://127.0.0.1:%d/api/config" % port, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def pick_port(requested):
    if requested is not None:
        if not port_free(requested):
            die("port %d is already in use; choose another with --port" % requested)
        return requested
    for port in range(8000, 8020):
        if port_free(port):
            return port
    die("no free port between 8000 and 8019; choose one with --port")


def serve(port):
    """Runs inside .venv: the actual web server."""
    import logging
    import mimetypes
    import uvicorn

    # Some Windows registries map .js to text/plain, which leaves the page blank.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    LOGS.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(str(LOGS / "server.log"), encoding="utf-8")])
    sys.path.insert(0, str(ROOT / "src"))
    os.environ.setdefault("LUNA_LIVE", "1")  # background updates; LUNA_OFFLINE=1 disables all fetching
    STATE.write_text(json.dumps({"pid": os.getpid(), "port": port}), encoding="utf-8")
    uvicorn.run("api.main:app", host="127.0.0.1", port=port, log_level="warning")


def start(port, browser):
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        die("frontend/dist is missing. Restore it with git, or build it: cd frontend && npm ci && npm run build")
    url = "http://127.0.0.1:%d" % port
    proc = subprocess.Popen([str(PY), str(ROOT / "run.py"), "--serve", "--port", str(port)],
                            cwd=str(ROOT), env=child_env())
    signal.signal(signal.SIGTERM, lambda *_: proc.terminate())

    def announce():
        for _ in range(600):
            if proc.poll() is not None:
                return
            if responds(port):
                say("running at %s   (Ctrl+C to stop)" % url)
                if browser:
                    webbrowser.open(url)
                return
            time.sleep(0.2)
        say("the server has not answered yet; try %s in a browser" % url)

    threading.Thread(target=announce, daemon=True).start()
    try:
        code = proc.wait()
    except KeyboardInterrupt:
        try:
            code = proc.wait(timeout=10)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            proc.kill()
            code = proc.wait()
        code = 0
    say("stopped")
    return 0 if code < 0 else code


def stop():
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        say("no running server recorded")
        return 0
    if responds(state["port"]):
        os.kill(state["pid"], signal.SIGTERM)
        say("stopped server (PID %d, port %d)" % (state["pid"], state["port"]))
    else:
        say("the recorded server is not running")
    STATE.unlink()
    return 0


def main():
    use_newer_python()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, help="default: 8000, or the next free port")
    ap.add_argument("--no-browser", action="store_true")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--setup-only", action="store_true")
    mode.add_argument("--test", action="store_true")
    mode.add_argument("--stop", action="store_true")
    mode.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--dev", action="store_true", help="also install test and experiment requirements")
    args = ap.parse_args()
    if args.serve:
        serve(args.port or 8000)
        return 0
    if args.stop:
        return stop()
    ensure_venv()
    ensure_requirements("requirements-dev.txt" if args.test or args.dev else "requirements.txt")
    ensure_data()
    if args.test:
        return subprocess.call([str(PY), "-m", "pytest", "-q"], cwd=str(ROOT), env=child_env())
    if args.setup_only:
        say("setup complete; start with: python run.py")
        return 0
    return start(pick_port(args.port), not args.no_browser)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
