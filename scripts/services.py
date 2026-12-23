import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

base = Path(".local") / os.environ["MODE"]
base.mkdir(mode=0o700, exist_ok=True)
api = os.environ["API_PORT"]
web = os.environ["WEB_PORT"]
commands = {
    "api": [
        sys.executable,
        "-m",
        "uvicorn",
        "app.api:app",
        "--host",
        "127.0.0.1",
        "--port",
        api,
        "--no-access-log",
        "--no-proxy-headers",
    ],
    "web": ["node", "node_modules/vite/bin/vite.js", "--port", web],
}
for name in ["dispatch", "submit", "poll", "asset", "submit-2"]:
    if name == "submit-2" and os.environ["MODE"] != "mock":
        continue
    commands[name] = [sys.executable, "-m", "app.jobs", name.split("-")[0]]


def identity(pid):
    return subprocess.run(
        ["ps", "-p", str(pid), "-o", "lstart=,command="],
        check=False,
        capture_output=True,
        text=True,
    ).stdout.strip()


for name, cmd in commands.items():
    if len(sys.argv) > 2 and name not in sys.argv[2:]:
        continue
    file = base / (name + ".pid")
    if file.exists():
        pid, stamp = file.read_text().split("\n", 1)
        if stamp and identity(pid) == stamp:
            if sys.argv[1] == "up":
                continue
            os.kill(int(pid), signal.SIGTERM)
            for _ in range(80):
                if identity(pid) != stamp:
                    break
                time.sleep(0.1)
            else:
                raise SystemExit("Still running: " + name)
        file.unlink()
    if sys.argv[1] == "down":
        continue
    if name in ("api", "web"):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", int(api if name == "api" else web))) == 0:
                raise SystemExit("Port occupied: " + name)
    log = base / (name + ".log")
    if log.exists() and log.stat().st_size > 5000000:
        log.replace(log.with_suffix(".old.log"))
    with log.open("ab") as f:
        env = os.environ.copy()
        if name == "api" and sys.platform == "darwin":
            env["LOCAL_MAC"] = "1"
            if Path(".local/dev-admin").is_file():
                env["LOCAL_ADMIN"] = "1"
        if name == "web":
            env = {k: env[k] for k in ["PATH", "HOME", "API_PORT", "WEB_PORT"]}
        proc = subprocess.Popen(
            cmd,
            stdout=f,
            stderr=f,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            cwd="frontend" if name == "web" else ".",
            env=env,
        )
        time.sleep(0.09)
        file.write_text(str(proc.pid) + "\n" + identity(proc.pid))
if sys.argv[1] == "up":
    for url in [f"http://127.0.0.1:{api}/ready", f"http://127.0.0.1:{web}/"]:
        for _ in range(60):
            try:
                with urllib.request.urlopen(url, timeout=2) as r:
                    print(url, r.status)
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise SystemExit("Startup failed. Check " + str(base))
