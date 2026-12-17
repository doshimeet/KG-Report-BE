#!/usr/bin/env python3
"""Run Development DataWorkBench on your own computer with one Python file: no Docker, no PowerShell or shell script.

    python run.py            the same as "up"
    python run.py up         install what is missing, start the API, the worker and the front end, and print the links
    python run.py status     what is running
    python run.py --gateway  use the company AI gateway: it stops and says what is missing in .env.local until the gateway is filled in
    python run.py --api-only start only the API and the worker (no front end, no Node.js needed); "python run.py api" does the same
    python run.py logs [api|worker|web]
    python run.py down       stop everything

What it does, in order:
  1. checks Python 3.13 and Node.js 20.9 or later (it says what to install when one is missing);
  2. finds the front end (the folder Report-FE beside this one, or ATLAS_WEB_DIR); it says so when it is not there: you clone it yourself;
  3. makes .venv and installs the API's packages, and runs "npm ci" in the front end (both only when something changed);
  4. writes .env.local from .env.example when there is none, with the local queue (jobs wait in the database, no Service Bus) and
     exports in the folder exports/;
  5. starts the API, the worker and the front end as background programs, waits until they answer and prints where to open.

Needs nothing else: SQLite for the data, the database itself as the job queue (QUEUE_CONNECTION=local) and a folder for exported files.
Settings: ATLAS_API_PORT (default 8000), ATLAS_WEB_PORT (3000), ATLAS_WEB_DIR. A busy port is skipped for the next free one.

Data leaves this computer in two cases, both off or public-only by default: Data360 (DATA360_URL, the public World Bank MCP endpoint; only
codes, years and the search text a person types are sent) and the AI model (MODEL_URL, empty: no model is called and a template writes).
A model address must be one you may send report content to (the company gateway or a model on this computer), never a public service.
Only the Python standard library is used here.

On a locked-down computer (only Python and Node.js, no Docker):
  - Python 3.13 is needed. ATLAS_PYTHON=<path to python.exe or python3> picks one when several are installed. ATLAS_ALLOW_OLDER_PYTHON=1
    accepts 3.11 or 3.12 (NOT tested: the project declares 3.13).
  - Behind a company proxy set HTTPS_PROXY (pip, npm and git use it). For a company certificate set SSL_CERT_FILE (Python, pip) and
    NODE_EXTRA_CA_CERTS (Node, npm). run.py's own checks of this computer never go through the proxy.
  - The summary says whether Data360 can be reached from this computer; when it cannot, only the saved replies in data360-replies/ answer.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".run"
RUN, LOGS = STATE / "pids", STATE / "logs"
ENV_FILE = ROOT / ".env.local"
WINDOWS = os.name == "nt"
DATA360 = "https://maimcpext.worldbank.org/ext/data360/mcp"
API_PORT = int(os.environ.get("ATLAS_API_PORT", "8000"))
WEB_PORT = int(os.environ.get("ATLAS_WEB_PORT", "3000"))
WEB_DIR = Path(os.environ.get("ATLAS_WEB_DIR", str(ROOT.parent / "Report-FE" / "frontend"))).expanduser()


def stop(msg):
    print(msg)
    sys.exit(1)


def say(msg):
    print(msg, flush=True)


def run(cmd, cwd=None, env=None, quiet=False):
    """Run a program and show its output; the exit code is what counts."""
    kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL} if quiet else {}
    return subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, **kw).returncode


# ---- what is needed ---------------------------------------------------------------------------------------------------------------

def python313():
    """The Python to make the virtual environment with: ATLAS_PYTHON, this one, or another on the PATH (py -3.13 on Windows)."""
    floor = (3, 11) if os.environ.get("ATLAS_ALLOW_OLDER_PYTHON") else (3, 13)
    asked = os.environ.get("ATLAS_PYTHON")
    candidates = [[asked]] if asked else [[sys.executable], ["py", "-3.13"], ["python3.13"], ["python3"], ["python"]]
    seen = []
    for cmd in candidates:
        exe = cmd[0] if os.path.isabs(cmd[0]) else shutil.which(cmd[0])
        if not exe:
            continue
        probe = subprocess.run([exe, *cmd[1:], "-c", "import sys;print('%d.%d' % sys.version_info[:2])"], capture_output=True, text=True)
        if probe.returncode != 0:
            continue
        found = tuple(int(x) for x in probe.stdout.strip().split("."))
        if found >= floor:
            if found < (3, 13):
                say(f"WARNING: Python {probe.stdout.strip()} is older than the 3.13 this project declares; it has not been tested here.")
            return [exe, *cmd[1:]]
        seen.append(f"{exe} is {probe.stdout.strip()}")
    stop(f"Python {'3.11' if floor == (3, 11) else '3.13'} or later is needed (https://www.python.org/downloads/)."
         + (f" Found: {'; '.join(seen)}." if seen else "")
         + " Install it, or set ATLAS_PYTHON to its path, then run this file again.")


def venv_python():
    for p in (ROOT / ".venv" / "Scripts" / "python.exe", ROOT / ".venv" / "bin" / "python"):
        if p.exists():
            return str(p)
    return None


def check_node():
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        stop("Node.js 20.9 or later is needed (https://nodejs.org, the LTS version). Install it, then run this file again.")
    out = subprocess.run([node, "-v"], capture_output=True, text=True).stdout.strip().lstrip("v")
    try:
        major, minor = (int(x) for x in out.split(".")[:2])
    except ValueError:
        stop(f"Could not read the Node.js version ({out!r}).")
    if (major, minor) < (20, 9):
        stop(f"Node.js is too old (v{out}); 20.9 or later is needed.")
    return node, npm


def find_web():
    """The front end's folder (the one with package.json). You clone it yourself: Report-FE beside this folder, or any folder named in ATLAS_WEB_DIR."""
    if (WEB_DIR / "package.json").exists():
        return WEB_DIR
    where = "ATLAS_WEB_DIR" if "ATLAS_WEB_DIR" in os.environ else "the default place (a folder Report-FE beside this one)"
    stop(f"The front end was not found: there is no package.json in {WEB_DIR}, which is {where}.\n"
         "Clone the front end yourself and either put it beside this folder as Report-FE (so that Report-FE/frontend/package.json exists) "
         "or set ATLAS_WEB_DIR to the folder that holds its package.json, then run this file again.")
    return WEB_DIR


# ---- the API's packages -----------------------------------------------------------------------------------------------------------

def dependencies(vpy):
    """The packages of [project] dependencies in pyproject.toml (the dev group is left out)."""
    code = ("import tomllib,json,sys;d=tomllib.load(open(sys.argv[1],'rb'));print(json.dumps(d['project']['dependencies']))")
    out = subprocess.run([vpy, "-c", code, str(ROOT / "pyproject.toml")], capture_output=True, text=True)
    if out.returncode != 0:
        stop("Could not read the dependencies from pyproject.toml.")
    return json.loads(out.stdout)


def make_venv(py):
    say("Making the virtual environment .venv ...")
    if run([*py, "-m", "venv", ROOT / ".venv"]) != 0:
        stop("Could not create the virtual environment.")


def setup_python(py):
    if not venv_python():
        make_venv(py)
    elif run([venv_python(), "-m", "pip", "--version"], quiet=True) != 0:
        # An existing .venv made by another tool (uv makes venvs without pip): keep it and put pip into it.
        say("The existing .venv has no pip (another tool probably made it). Adding pip to it ...")
        if run([venv_python(), "-m", "ensurepip", "--upgrade"], quiet=True) != 0:
            say("That did not work, so the .venv is made again.")
            shutil.rmtree(ROOT / ".venv", ignore_errors=True)
            (STATE / "python-installed.json").unlink(missing_ok=True)
            make_venv(py)
    vpy = venv_python()
    if run([vpy, "-m", "pip", "--version"], quiet=True) != 0:
        stop("The virtual environment .venv has no pip and could not be repaired. Delete the .venv folder and run again.")
    marker = STATE / "python-installed.json"
    wanted = {"python": subprocess.run([vpy, "-c", "import sys;print(sys.version)"], capture_output=True, text=True).stdout.strip(),
              "deps": dependencies(vpy)}
    if marker.exists() and json.loads(marker.read_text()) == wanted:
        return vpy
    say("Installing the API's packages (a minute or two the first time) ...")
    STATE.mkdir(exist_ok=True)
    if run([vpy, "-m", "pip", "install", "--disable-pip-version-check", "-q", *wanted["deps"]]) != 0:
        stop("pip install failed. Behind a company proxy set HTTPS_PROXY; for a company certificate set SSL_CERT_FILE (or PIP_CERT); for a private package index set PIP_INDEX_URL.")
    marker.write_text(json.dumps(wanted))
    return vpy


# ---- the front end's packages -----------------------------------------------------------------------------------------------------

def setup_web(web, npm):
    lock = web / "package-lock.json"
    marker = STATE / "web-installed.txt"
    stamp = f"{lock.stat().st_mtime_ns if lock.exists() else 0}"
    if (web / "node_modules").exists() and marker.exists() and marker.read_text() == stamp:
        return
    say("Installing the front end's packages with npm (several minutes the first time) ...")
    ok = run([npm, "ci", "--no-audit", "--no-fund"], cwd=web) == 0 if lock.exists() else False
    if not ok and run([npm, "install", "--no-audit", "--no-fund"], cwd=web) != 0:
        stop("npm install failed in the front end. Behind a company proxy set HTTPS_PROXY; for a company certificate set NODE_EXTRA_CA_CERTS; for a private registry set npm_config_registry.")
    STATE.mkdir(exist_ok=True)
    marker.write_text(stamp)


# ---- the settings file ------------------------------------------------------------------------------------------------------------

def read_env():
    values = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
            if m and not line.lstrip().startswith("#"):
                values[m.group(1)] = m.group(2).strip()
    return values


GATEWAY_NAMES = ("GATEWAY_CHAT_URL", "GATEWAY_TOKEN", "GATEWAY_TENANT_ID", "GATEWAY_CLIENT_ID", "GATEWAY_CLIENT_SECRET", "GATEWAY_SCOPE",
                 "GATEWAY_SUBSCRIPTION_KEY", "GATEWAY_CA_BUNDLE")


def check_gateway(vpy):
    """--gateway: the company AI gateway must be filled in. Adds the empty lines to .env.local when they are missing, then asks the app
    itself (app/gateway.py) what is still empty, and stops with that list: names only, never values."""
    text = ENV_FILE.read_text(encoding="utf-8")
    absent = [n for n in GATEWAY_NAMES if not re.search(rf"(?m)^{n}=", text)]
    if absent:
        ENV_FILE.write_text(text.rstrip("\n") + "\n\n# The company AI gateway (see .env.example)\n" + "".join(f"{n}=\n" for n in absent),
                            encoding="utf-8", newline="\n")
    out = subprocess.run([vpy, "-c", "from app import gateway; print(chr(10).join(gateway.problems()))"], capture_output=True, text=True,
                         cwd=ROOT, env=api_env(vpy, API_PORT, WEB_PORT))
    if out.returncode != 0:
        stop("Could not read the settings: " + (out.stderr.strip().splitlines() or ["no answer"])[-1][:200])
    if todo := [line for line in out.stdout.splitlines() if line.strip()]:
        stop("The company AI gateway is not set up yet. Open .env.local in this folder, fill in what is missing, save it and run this again:\n"
             + "".join(f"  - {line}\n" for line in todo)
             + "(MODEL_NAME is the gateway's name for the model. Ask whoever runs the gateway for the other values, and keep them private.)")


def init_env():
    """.env.local from the example, for a run with no container: the database is the queue and exports go to a folder."""
    if ENV_FILE.exists():
        return False
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    for key, value in (("QUEUE_CONNECTION", "local"), ("FILES_CONNECTION", "folder:exports"), ("DATA360_URL", DATA360)):
        text = re.sub(rf"(?m)^{key}=.*$", lambda _m: f"{key}={value}", text)
    ENV_FILE.write_text(text, encoding="utf-8", newline="\n")
    return True


# ---- ports and the programs' environment ------------------------------------------------------------------------------------------

def busy(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def free_port(preferred, taken=()):
    for port in range(preferred, preferred + 30):
        if port not in taken and not busy(port):
            return port
    stop(f"No free port from {preferred} to {preferred + 29}. Set ATLAS_API_PORT and ATLAS_WEB_PORT.")


def ports_file():
    return STATE / "ports.json"


def saved_ports():
    try:
        return json.loads(ports_file().read_text())
    except (OSError, ValueError):
        return None


def api_env(vpy, api_port, web_port):
    web_port = web_port or WEB_PORT      # without a front end the address in the CORS list is only the usual one
    env = dict(os.environ)
    # An environment variable wins over .env.local, so the front end's address is always the one in use.
    env["CORS_ORIGINS"] = json.dumps([f"http://localhost:{web_port}", f"http://127.0.0.1:{web_port}"])
    env["APP_ENV"] = env.get("APP_ENV", "local")
    env["PYTHONUNBUFFERED"] = "1"      # the log files show lines as they happen
    # A Python from python.org on macOS has no certificate bundle of its own: point it at certifi's (it is installed with the Azure packages).
    if "SSL_CERT_FILE" not in env:
        ca = subprocess.run([vpy, "-c", "import certifi;print(certifi.where())"], capture_output=True, text=True)
        if ca.returncode == 0 and ca.stdout.strip():
            env["SSL_CERT_FILE"] = ca.stdout.strip()
    return env


def web_env(api_port, web_port):
    env = dict(os.environ)
    env.update(NEXT_PUBLIC_API_BASE_URL=f"http://localhost:{api_port}/api/v1", NEXT_PUBLIC_API_LIVE="all",
               NEXT_PUBLIC_DATA_MODE="live", NEXT_PUBLIC_AUTH_BYPASS="true", NEXT_TELEMETRY_DISABLED="1",
               PORT=str(web_port))
    return env


# ---- processes --------------------------------------------------------------------------------------------------------------------

def pid_of(name):
    f = RUN / f"{name}.pid"
    if not f.exists():
        return None
    try:
        pid = int(f.read_text().strip())
    except ValueError:
        return None
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return pid if str(pid) in out else None
    try:
        os.kill(pid, 0)
        return pid
    except OSError:
        return None


def start(name, cmd, cwd, env):
    """Start a program detached from this window; its pid goes to .run/pids, its output to .run/logs."""
    existing = pid_of(name)
    if existing:
        say(f"  {name} already running (pid {existing})")
        return
    RUN.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    out = open(LOGS / f"{name}.log", "ab")
    kw = {}
    if WINDOWS:
        kw["creationflags"] = 0x08000000 | 0x00000200   # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **kw)
    (RUN / f"{name}.pid").write_text(str(p.pid))
    say(f"  started {name} (pid {p.pid}, log .run/logs/{name}.log)")


def stop_named(name):
    pid = pid_of(name)
    if pid:
        if WINDOWS:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            try:
                os.killpg(os.getpgid(pid), signal.SIGTERM)
            except OSError:
                pass
        say(f"  stopped {name}")
    (RUN / f"{name}.pid").unlink(missing_ok=True)


# Checks of this computer's own servers never go through a company proxy (HTTP_PROXY would send 127.0.0.1 to it).
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def answers(url, timeout=3):
    try:
        with LOCAL.open(url, timeout=timeout) as r:
            return r.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500
    except (OSError, ValueError):
        return False


def wait_for(url, what, seconds, name):
    for i in range(seconds):
        if answers(url):
            return True
        if not pid_of(name):
            stop(f"{what} stopped while starting. See .run/logs/{name}.log")
        time.sleep(1)
    return False


# ---- commands ---------------------------------------------------------------------------------------------------------------------

def cmd_up(watch=True, api_only=False, gateway=False):
    """api_only: the API and the worker only. The front end is not looked for, and Node.js is not needed."""
    py = python313()
    node, npm = (None, None) if api_only else check_node()
    vpy = setup_python(py)
    web = None if api_only else find_web()
    if not api_only:
        setup_web(web, npm)
    made = init_env()
    if gateway:
        check_gateway(vpy)
    saved = saved_ports() if pid_of("api") else None
    if saved:
        api_port, web_port = saved["api"], saved["web"]
    else:
        api_port = free_port(API_PORT)
        web_port = None if api_only else free_port(WEB_PORT, taken=(api_port,))
        STATE.mkdir(exist_ok=True)
        ports_file().write_text(json.dumps({"api": api_port, "web": web_port}))
    if not saved and api_only and api_port != API_PORT:
        say(f"Ports: the API uses {api_port} (the usual one is busy).")
    elif not saved and not api_only and (api_port, web_port) != (API_PORT, WEB_PORT):
        say(f"Ports: the API uses {api_port} and the front end {web_port} (the usual ones are busy).")
    say("Starting:")
    start("api", [vpy, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", api_port, "--no-access-log"], ROOT, api_env(vpy, api_port, web_port))
    start("worker", [vpy, "-m", "app.worker"], ROOT, api_env(vpy, api_port, web_port))
    if not api_only:
        next_bin = web / "node_modules" / "next" / "dist" / "bin" / "next"
        start("web", [node, next_bin, "dev", "--port", web_port], web, web_env(api_port, web_port))
    say("Waiting for the API ...")
    if not wait_for(f"http://127.0.0.1:{api_port}/api/v1/health", "The API", 90, "api"):
        stop("The API did not answer in 90 seconds. See .run/logs/api.log")
    if not api_only:
        say("Waiting for the front end (the first start compiles the pages and can take a minute) ...")
        if not wait_for(f"http://127.0.0.1:{web_port}/", "The front end", 240, "web"):
            stop("The front end did not answer in 4 minutes. See .run/logs/web.log")
    say("Checking that Data360 can be reached from this computer ...")
    env = api_env(vpy, api_port, web_port)
    summary(api_port, web_port, made, data360_check(vpy, read_env().get("DATA360_URL", ""), env))
    if watch and sys.stdout.isatty():
        follow_logs(("api", "worker") if api_only else ("api", "worker", "web"))


def data360_check(vpy, url, env):
    """Can this computer reach the Data360 endpoint? One MCP "initialize" message (it carries only the name of this client), with the same
    certificates the API uses. Returns a short sentence."""
    if not url:
        return "OFF: only the saved replies in data360-replies/ answer"
    code = ("import json,sys,urllib.request\n"
            "r=urllib.request.Request(sys.argv[1],json.dumps({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18',"
            "'capabilities':{},'clientInfo':{'name':'atlas-run-check','version':'0.1'}}}).encode(),{'Content-Type':'application/json',"
            "'Accept':'application/json, text/event-stream','User-Agent':'mcp-client/0.1'})\n"
            "urllib.request.urlopen(r,timeout=15).read(200)\n")
    out = subprocess.run([vpy, "-c", code, url], capture_output=True, text=True, env=env)
    if out.returncode == 0:
        return f"live from {url} (reachable from this computer)"
    reason = (out.stderr.strip().splitlines() or ["no answer"])[-1][:110]
    return (f"NOT reachable from this computer ({reason}). Only the saved replies in data360-replies/ answer; "
            "behind a company proxy set HTTPS_PROXY, for a company certificate SSL_CERT_FILE")


def summary(api_port, web_port, made, data360_line):
    env = read_env()
    queue = env.get("QUEUE_CONNECTION", "")
    model = env.get("MODEL_URL", "")
    line = "=" * 74
    say("")
    say(line)
    say(" DEVELOPMENT DATAWORKBENCH IS RUNNING")
    if web_port:
        say(f"   Open this:        http://localhost:{web_port}   (sign in on the landing page; no account is needed here)")
    else:
        say("   Front end:        not started (--api-only)")
    say(f"   API:              http://localhost:{api_port}/api/v1      docs: http://localhost:{api_port}/api/v1/docs")
    say("")
    say(f"   Jobs:             {'wait in the database; the worker runs them' if queue == 'local' else 'queue ' + (queue.split(';')[0] if queue else 'not set')}")
    say(f"   Data360:          {data360_line}")
    if env.get("GATEWAY_CHAT_URL"):
        say(f"   AI model:         on: the company gateway, model {env.get('MODEL_NAME') or '(MODEL_NAME is empty)'} (it receives report content: keep it private)")
    else:
        say(f"   AI model:         {'on: ' + model + ' (it receives report content: keep it private)' if model else 'off: a template writes the text'}")
    say(f"   Settings file:    .env.local{' (just made from .env.example)' if made else ''}")
    say(f"   Logs:             .run/logs/   (python run.py logs api | worker{'' if not web_port else ' | web'})")
    say("   Stop it:          python run.py down")
    say(line)


def cmd_status():
    ports = saved_ports()
    for name in ("api", "worker", "web"):
        pid = pid_of(name)
        say(f"{name:7} {'running (pid ' + str(pid) + ')' if pid else 'not running'}")
    if ports:
        say(f"API  answers: {answers(f'http://127.0.0.1:{ports['api']}/api/v1/health')}   (http://localhost:{ports['api']}/api/v1)")
        if ports.get("web"):
            say(f"Web  answers: {answers(f'http://127.0.0.1:{ports['web']}/')}   (http://localhost:{ports['web']})")


def follow_logs(names, first=15):
    """Show the newest lines of each log, then keep printing new ones until Ctrl+C. Watching never stops the program: it keeps running."""
    say("")
    say(f"Logs ({' + '.join(names)}), live. Press Ctrl+C to stop watching; the program keeps running (python run.py down stops it).")
    say("")
    files = {}
    try:
        for n in names:
            f = LOGS / f"{n}.log"
            if f.exists():
                size = f.stat().st_size
                for line in f.read_text(errors="replace").splitlines()[-first:]:
                    say(f"[{n}] {line}")
                files[n] = [f, size]
        while True:
            for n, state in files.items():
                f, pos = state
                size = f.stat().st_size if f.exists() else 0
                if size < pos:        # the log was started again
                    pos = 0
                if size > pos:
                    with open(f, "rb") as fh:
                        fh.seek(pos)
                        chunk = fh.read()
                    state[1] = pos + len(chunk)
                    for line in chunk.decode(errors="replace").splitlines():
                        say(f"[{n}] {line}")
                else:
                    state[1] = pos
            time.sleep(0.4)
    except KeyboardInterrupt:
        say("")
        say("Stopped watching. It is still running. Stop it with: python run.py down")


def cmd_logs(name, follow=False):
    f = LOGS / f"{name}.log"
    if name not in ("api", "worker", "web") or not f.exists():
        stop("usage: python run.py logs api | worker | web [-f] (a log exists once it has been started)")
    if follow:
        follow_logs((name,), first=60)
        return
    for line in f.read_text(errors="replace").splitlines()[-60:]:
        say(line)


def cmd_down():
    for name in ("web", "worker", "api"):
        stop_named(name)
    ports_file().unlink(missing_ok=True)
    say("Stopped. Your reports are kept in atlas.db.")


def main(argv):
    flags = [a for a in argv if a.startswith("-")]
    argv = [a for a in argv if not a.startswith("-")]
    command = argv[0] if argv else "up"
    if command in ("up", "api"):
        cmd_up(watch="--no-logs" not in flags and not os.environ.get("ATLAS_NO_LOGS"),
               api_only=command == "api" or "--api-only" in flags, gateway="--gateway" in flags)
    elif command == "status":
        cmd_status()
    elif command == "logs":
        cmd_logs(argv[1] if len(argv) > 1 else "api", follow="-f" in flags)
    elif command == "down":
        cmd_down()
    else:
        stop("usage: python run.py [up] [--no-logs] [--api-only] [--gateway] | api | status | logs [api|worker|web] [-f] | down")


if __name__ == "__main__":
    main(sys.argv[1:])
