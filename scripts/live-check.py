"""Private local staging for an operator-reviewed single live task. No automatic submission."""

import hashlib
import json
import os
import sys
from pathlib import Path

import httpx

os.umask(0o077)
c = httpx.Client(base_url="http://127.0.0.1:18001", timeout=130, trust_env=False)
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
kind = sys.argv[1]
if kind not in ("text", "image"):
    raise SystemExit("Specify text or image")
path = Path(".local/quote-" + kind)


def checked(r):
    if r.status_code >= 400:
        raise SystemExit(r.json()["error"]["code"])
    return r.json()


if sys.argv[2] == "estimate":
    if path.exists() and json.loads(path.read_text()).get("id"):
        raise SystemExit("Existing task. Query only.")
    p = dict(
        model="seedance-mini",
        mode=kind + "-to-video",
        prompt="A small red paper boat drifts slowly on a calm blue lake in warm sunrise light. Static wide shot, gentle ripples, no text.",
        resolution="480p",
        aspect_ratio="16:9",
        frames=97,
    )
    if kind == "image":
        image = Path(sys.argv[3])
        p["reference_assets"] = [
            checked(
                c.post(
                    "/v1/assets",
                    files={"file": (image.name, image.read_bytes(), "image/png")},
                )
            )["id"]
        ]
    q = checked(c.post("/admin/estimate", json=p))
    print("Estimate", q["estimate"], "Available", q["available"])
    path.write_text(json.dumps(dict(body=p, quote=q)))
else:
    v = json.loads(path.read_text())
    if sys.argv[2] == "submit":
        if v.get("id"):
            raise SystemExit("Existing task. Query only.")
        if len(sys.argv) != 4 or sys.argv[3] != "approved-" + v["quote"]["estimate"]:
            raise SystemExit("Explicit approval required")
        result = checked(
            c.post(
                "/v1/videos/generations",
                json=v["body"],
                headers={
                    "X-Approval": v["quote"]["quote"],
                    "Idempotency-Key": "accept-"
                    + hashlib.sha256(json.dumps(v["body"]).encode()).hexdigest(),
                },
            )
        )
        v["id"] = result["id"]
        path.write_text(json.dumps({"id": v["id"]}))
    t = checked(c.get("/v1/videos/generations/" + v["id"]))
    print(t["id"], t["status"], t["error"])
