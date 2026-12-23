"""Six concurrent local mock submissions. Never target a live gateway."""

import os
import secrets
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

base = "http://127.0.0.1:" + os.environ["API_PORT"]
client = httpx.Client(base_url=base, trust_env=False, timeout=10)
if client.get("/health").json().get("mode") != "mock":
    raise SystemExit("Mock only")
login = client.post(
    "/admin/login",
    json={
        "username": "admin",
        "password": (
            Path(".local/dev-admin")
            if Path(".local/dev-admin").exists()
            else Path(".local/admin-mock")
        )
        .read_text()
        .strip(),
    },
).raise_for_status()
client.headers["X-CSRF"] = login.json()["csrf"]
route = "/v1/videos/generations"
p = dict(
    model="mock-video",
    mode="text-to-video",
    prompt="Local concurrency test",
    resolution="480p",
    duration=3,
    aspect_ratio="16:9",
)


def task(_):
    start = time.monotonic()
    r = client.post(
        route, json=p, headers={"Idempotency-Key": secrets.token_hex(16)}
    ).raise_for_status()
    accepted = time.monotonic() - start
    tid = r.json()["id"]
    for _ in range(50):
        time.sleep(0.45)
        row = client.get(route + "/" + tid).raise_for_status().json()
        if row["status"] == "succeeded":
            assert sum(e["status"] == "SUBMITTING" for e in row["events"]) == 1
            return tid, accepted, time.monotonic() - start
    raise RuntimeError("Mock did not finish")


with ThreadPoolExecutor(max_workers=6) as pool:
    rows = list(pool.map(task, range(6)))
assert len(set(r[0] for r in rows)) == 6
print("Mock success", len(rows), "failures 0")
for i, key in enumerate(["accepted", "completed"], 1):
    values = [r[i] for r in rows]
    print(
        key, "median %.3f max %.3f seconds" % (statistics.median(values), max(values))
    )
