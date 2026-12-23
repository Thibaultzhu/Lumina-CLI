"""Read-only verification of two previously authorized local acceptance tasks."""

import hashlib
import json
import subprocess
from pathlib import Path

import httpx
from app.core import base, db, mock, one
from app.storage import store, verify

if mock:
    raise SystemExit("Requires the isolated Live environment")
with httpx.Client(base_url=base, trust_env=False, timeout=30) as c:
    c.post(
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
    for name in ("text", "image"):
        tid = json.loads(Path(".local/quote-" + name).read_text())["id"]
        t = c.get("/v1/videos/generations/" + tid).raise_for_status().json()
        assert t["status"] == "succeeded" and t["mode"] == "lumina"
        assert sum(e["status"] == "SUBMITTING" for e in t["events"]) == 1
        with db() as cur:
            row = one(
                cur,
                "select tenant_id,result_object_key from generation_tasks where id=%s",
                tid,
            )
        path = store.path(row["tenant_id"], row["result_object_key"])
        verify(path)
        signed = t["output"]["url"]
        assert signed.startswith(base + "/files/")
        download = c.get(signed + "&download=true")
        assert download.status_code == 200 and download.headers[
            "content-disposition"
        ].startswith("attachment")
        assert download.content == path.read_bytes()
        subprocess.run(
            ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
            check=True,
        )
        print(
            name,
            tid,
            len(download.content),
            "bytes",
            "SHA256",
            hashlib.sha256(download.content).hexdigest(),
        )
