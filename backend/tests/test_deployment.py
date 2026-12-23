"""Deployment regression tests. Network traffic stays inside TestClient."""

import time

import pytest
from fastapi.testclient import TestClient

from app import connections, deployment
from app.api import app
from app.core import db, env, mock, uid
from app.jobs import work
from app.providers import Fault
from app.registry import sync

assert mock and env["TEST_STACK"] == "lumina-spec"
config = "/admin/deployment"
cloud = "https://api.example.org/gateway"
lan = "http://192.168.3.18:8070"


@pytest.fixture
def site(platform_admin, monkeypatch):
    sync()
    a = platform_admin
    old = a.get(config).json()
    monkeypatch.setattr(deployment, "allowed", [old["api_url"], lan, cloud])

    def update(url, seconds=600):
        v = a.get(config).json()["version"]
        return a.patch(config, json=dict(version=v, sync_seconds=seconds, api_url=url))

    try:
        yield a, update
    finally:
        assert update(old["api_url"], old["sync_seconds"]).status_code == 200


@pytest.mark.parametrize(
    "bad",
    [
        "https://user:pass@example.org",
        "https://evil.example/?x=1",
        "https://api.example.org/../x",
        "http://public.example.com",
        "https://api.example.org:65536",
        "https://api.example.org#oops",
        "https://api.example.org/%2f",
        "https://api.example.org//sub",
        "https://bad.example/\n",
        "//api.example.org",
    ],
)
def test_base_syntax(bad):
    with pytest.raises(ValueError):
        deployment.normalize(bad)


def test_config_authority(site):
    a, update = site
    old = a.get(config).json()
    assert update("https://untrusted.example.org").status_code == 422
    assert update(lan, 59).status_code == 422
    assert update(lan, 604801).status_code == 422
    assert update(lan).status_code == 200
    assert (
        a.patch(
            config, json=dict(api_url=cloud, sync_seconds=360, version=old["version"])
        ).status_code
        == 409
    )
    for base in [lan, cloud]:
        assert update(base + "/").status_code == 200
        assert a.get("/admin/me").json()["base"] == base
        for path in ["/openapi.json", "/v1/models/mock-image/openapi.json"]:
            assert a.get(
                path,
                headers={
                    "X-Forwarded-Host": "wrong.invalid",
                    "X-Forwarded-Proto": "http",
                },
            ).json()["servers"] == [{"url": base}]
        assert base + "/openapi.json" in a.get("/swagger").text
        assert (
            a.get(
                "/openapi.json", headers={"Host": "untrusted.example.org"}
            ).status_code
            == 400
        )
        assert (
            a.get(
                "/admin/me", headers={"Origin": "https://untrusted.example.org"}
            ).status_code
            == 403
        )
    key = a.post(
        "/admin/keys", json=dict(name="config-test", models=["mock-image"])
    ).json()
    k = TestClient(app, headers={"Authorization": "Bearer " + key["key"]})
    assert k.get(config).status_code == 403
    assert (
        k.patch(config, json=dict(api_url=lan, version=1, sync_seconds=120)).status_code
        == 403
    )
    assert a.delete("/admin/keys/" + key["id"]).status_code == 200


def test_signed_files_follow_switch(site):
    a, update = site
    assert update(cloud).status_code == 200
    body = dict(
        model="mock-image",
        mode="t2i",
        model_parameters=dict(prompt="synthetic", count=2),
    )
    tid = a.post("/v1/images/generations", json=body).json()["id"]
    for _ in range(90):
        with db() as c:
            t = c.execute(
                "update generation_tasks set next_poll_at=now() where id=%s returning version,status",
                (tid,),
            ).fetchone()
        if t["status"] == "SUCCEEDED":
            break
        work(
            tid + ":" + str(t["version"]),
            {"QUEUED": "submit", "RUNNING": "poll", "DOWNLOADING": "asset"}[
                t["status"]
            ],
        )
        time.sleep(0.05)
    for base in [cloud, lan]:
        assert update(base).status_code == 200
        result = a.get("/v1/generations/" + tid).json()["output"]
        assert result["expires"] > time.time()
        assert len(result["urls"]) == 2
        for url in result["urls"]:
            assert url.startswith(base + "/files/")
            local = url[len(base) :]
            assert a.get(local + "&download=true").status_code == 200
            assert a.get(local.replace("sig=", "sig=a")).status_code in (403, 422)
            assert a.get(local.replace(str(result["expires"]), "1")).status_code == 403
        assert (
            a.get("/v1/generations?limit=1")
            .json()["items"][0]["output"]["url"]
            .startswith(base + "/files/")
        )


def test_personal_schedule(site, monkeypatch):
    a, update = site
    u = TestClient(app, client=(uid(), 1234))
    u.headers["X-CSRF"] = u.post(
        "/admin/register", json=dict(username=uid(), password=uid())
    ).json()["csrf"]
    assert u.get(config).status_code == 403
    assert u.post("/admin/connection", json={"method": "mock"}).status_code == 202

    def wait():
        for _ in range(100):
            status = u.get("/admin/sync").json()
            if status["status"] != "running":
                return status
            time.sleep(0.03)
        pytest.fail("sync timeout")

    state = wait()
    assert state["last_success"]
    assert update(cloud, 60).status_code == 200
    assert 0 < wait()["next_seconds"] <= 60
    assert (
        u.get("/v1/models/mock-image/openapi.json").json()["servers"][0]["url"] == cloud
    )
    with monkeypatch.context() as patch:
        patch.setattr(
            connections,
            "discover",
            lambda: (_ for _ in ()).throw(Fault("SYNC_FIXTURE_ERROR")),
        )
        assert u.post("/admin/sync").status_code == 200
        failed = wait()
        assert (
            failed["failure"] == "SYNC_FIXTURE_ERROR"
            and 290 < failed["next_seconds"] <= 300
        )
        assert failed["last_success"] == state["last_success"]
        assert u.get("/v1/models/mock-image").status_code == 200
    scope = "user:" + u.get("/admin/me").json()["tenant_id"]
    with db() as c:
        c.execute(
            "update sync_clock set attempted=now()-interval '6 minutes' where scope=%s",
            (scope,),
        )
    assert deployment.due(scope)
    assert u.post("/admin/sync").status_code == 200
    assert wait()["status"] == "ready"
    assert not deployment.due(scope)
    assert u.delete("/admin/connection").status_code == 200


def test_private_install_without_signup(monkeypatch):
    monkeypatch.setenv("ALLOW_REGISTRATION", "0")
    client = TestClient(app)
    assert client.get("/health").json()["registration"] is False
    result = client.post("/admin/register", json={"username": uid(), "password": uid()})
    assert (
        result.status_code == 403
        and result.json()["error"]["code"] == "REGISTRATION_DISABLED"
    )
