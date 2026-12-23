"""End-to-end exercise for a dedicated local Mock HTTPS rehearsal instance only."""

import secrets
import socket
import ssl
import sys
import time
from unittest.mock import patch

import httpx
from install import LOCAL, STACKS, load

folder = STACKS / ("lumina-" + sys.argv[1])
p = load(folder)
if (
    p["kind"] != "5"
    or p["mode"] != "mock"
    or p["bind"] != LOCAL
    or p["api"] != f"https://api.lumina.test:{p['port']}"
):
    sys.exit("Requires dedicated local HTTPS Mock instance")
resolve = socket.getaddrinfo


def loopback(host, *args, **kwargs):
    if host not in ("lumina.test", "api.lumina.test"):
        raise RuntimeError("Unexpected destination")
    return resolve(LOCAL, *args, **kwargs)


def exercise(c):
    if c.get("/health").json()["mode"] != "mock":
        sys.exit("Mock only")
    login = c.post(
        "/admin/login",
        json={"username": "admin", "password": (folder / "admin").read_text().strip()},
        headers={"Origin": p["web"]},
    )
    assert login.headers["access-control-allow-origin"] == p["web"]
    assert "secure" in login.headers["set-cookie"].lower()
    csrf = {"X-CSRF": login.json()["csrf"]}
    key = (
        c.post(
            "/admin/keys",
            json={"name": "Install test", "models": ["mock-video", "mock-image"]},
            headers=csrf,
        )
        .raise_for_status()
        .json()
    )
    try:
        h = {"Authorization": "Bearer " + key["key"]}
        c.cookies.clear()
        assert [m["id"] for m in c.get("/v1/models", headers=h).json()] == [
            "mock-video",
            "mock-image",
        ]
        assert c.get("/v1/models/mock-audio", headers=h).status_code in (403, 404)
        spec = (
            c.get("/v1/models/mock-image/openapi.json", headers=h)
            .raise_for_status()
            .json()
        )
        assert spec["servers"][0]["url"] == p["api"]
        route = "/v1/videos/generations"
        body = {
            "model": "mock-video",
            "mode": "text-to-video",
            "prompt": "Clouds over hills",
            "resolution": "480p",
            "aspect_ratio": "16:9",
            "duration": 3,
        }
        valid = (
            c.post("/v1/generations/validate", json=body, headers=h)
            .raise_for_status()
            .json()
        )
        assert valid["valid"] and not valid["submitted"]
        h["Idempotency-Key"] = secrets.token_hex(16)
        job = c.post(route, json=body, headers=h).raise_for_status().json()
        for _ in range(60):
            time.sleep(0.5)
            job = c.get(route + "/" + job["id"], headers=h).raise_for_status().json()
            if job["status"] == "succeeded":
                break
        url = job["output"]["url"]
        assert url.startswith(p["api"] + "/files/")
        data = c.get(url)
        assert data.status_code == 200 and data.content[4:8] == b"ftyp"
        assert c.get(url.split("?")[0]).status_code >= 400
        print("PASS Mock TLS, CORS, cookie, key scope, validation, signed MP4")
    finally:
        c.cookies.update(login.cookies)
        c.delete("/admin/keys/" + key["id"], headers=csrf).raise_for_status()


with (
    patch("socket.getaddrinfo", loopback),
    httpx.Client(
        base_url=p["api"],
        trust_env=False,
        verify=ssl.create_default_context(cafile=str(folder / "root.crt")),
    ) as client,
):
    exercise(client)
