import os
import secrets
import socket
from pathlib import Path

os.umask(0o077)
if not Path(".env").exists():
    with open(".env", "x") as f:
        for line in Path(".env.example").read_text().splitlines():
            k, v = line.split("=", 1)
            if k in ("SECRET", "PG_PASSWORD", "REDIS_PASSWORD"):
                v = secrets.token_hex(32)
            if k.endswith("_PORT"):
                with socket.socket() as s:
                    try:
                        s.bind(("127.0.0.1", int(v)))
                    except OSError:
                        s.bind(("127.0.0.1", 0))
                        v = str(s.getsockname()[1])
            print(k + "=" + v, file=f)
