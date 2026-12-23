import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

base = "http://127.0.0.1:" + os.environ["API_PORT"]
client = httpx.Client(base_url=base, trust_env=False)
assert client.get("/health").json()["mode"] == "mock"
result = client.post(
    "/admin/login",
    json=dict(
        username="admin",
        password=(
            Path(".local/dev-admin")
            if Path(".local/dev-admin").exists()
            else Path(".local/admin-mock")
        )
        .read_text()
        .strip(),
    ),
).raise_for_status()
client.headers.update({"X-CSRF": result.json()["csrf"]})
k = (
    client.post("/admin/keys", json=dict(name="Smoke check", models=["mock-video"]))
    .raise_for_status()
    .json()
)
try:
    with tempfile.TemporaryDirectory() as tmp:
        conf = Path(tmp) / "auth"
        conf.write_text('header = "Authorization: Bearer ' + k["key"] + '"')

        def curl(route, *args):
            return json.loads(
                subprocess.check_output(
                    ["curl", "-q", "-fsS", "--config", str(conf), base + route, *args]
                )
            )

        assert curl("/v1/models")[0]["provider"] == "mock"
        url = "/v1/videos/generations"
        body = dict(
            model="mock-video",
            mode="text-to-video",
            prompt="A wave breaks against a cliff.",
            resolution="480p",
            aspect_ratio="16:9",
            duration=3,
        )
        t = curl(
            url,
            "-H",
            "Idempotency-Key: " + secrets.token_hex(16),
            "--json",
            json.dumps(body),
        )
        print(t["id"], t["status"], flush=True)
        for _ in range(35):
            time.sleep(0.55)
            t = curl(url + "/" + t["id"])
            if t["status"] in (
                "succeeded",
                "failed",
                "review",
                "submission_unknown",
                "download_failed",
            ):
                break
        print([e["status"] for e in t["events"]], t["error"])
        assert t["output"]
        file = Path(tmp) / "sample.mp4"
        res = client.get(t["output"]["url"]).raise_for_status()
        file.write_bytes(res.content)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-xerror", "-i", str(file), "-f", "null", "-"],
            check=True,
        )
        print("MOCK HTTP + decode PASSED", len(res.content), "bytes")
finally:
    client.delete("/admin/keys/" + k["id"]).raise_for_status()
