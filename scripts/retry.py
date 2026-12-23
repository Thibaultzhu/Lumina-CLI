import json
import sys
from pathlib import Path

import httpx

c = httpx.Client(base_url="http://127.0.0.1:18001", trust_env=False)
assert c.get("/health").json()["mode"] == "lumina"
auth = c.post(
    "/admin/login",
    json={
        "username": "admin",
        "password": (
            Path(".local/dev-admin")
            if Path(".local/dev-admin").exists()
            else Path(".local/admin-lumina")
        )
        .read_text()
        .strip(),
    },
).raise_for_status()
c.headers["X-CSRF"] = auth.json()["csrf"]
tid = json.loads(Path(".local/quote-" + sys.argv[1]).read_text())["id"]
print(
    c.post(
        "/admin/tasks/" + tid + "/review", json={"action": "retry_download"}
    ).status_code
)
