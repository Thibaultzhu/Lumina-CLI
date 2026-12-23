"""Account isolation and onboarding using test workspaces only."""

import time
from pathlib import Path

import pytest
from cryptography.fernet import InvalidToken
from fastapi.testclient import TestClient

from app import connections
from app.api import app
from app.core import db, env, mock, uid
from app.providers import Fault, LuminaProvider

assert mock and env["TEST_STACK"] == "lumina-spec"


def register():
    c = TestClient(app, client=(uid("mock-client"), 1234))
    name = uid("member_")
    result = c.post("/admin/register", json=dict(username=name, password=uid()))
    assert result.status_code == 201, result.text
    c.headers["X-CSRF"] = result.json()["csrf"]
    return c


def bind(c, method="mock"):
    assert c.post("/admin/connection", json={"method": method}).status_code == 202
    for _ in range(100):
        current = c.get("/admin/connection").json()
        if not current["busy"]:
            assert current["status"] == "ready", current
            return
        time.sleep(0.02)
    pytest.fail("connection timeout")


@pytest.fixture
def ready():
    from app.registry import sync

    with db() as c:
        c.execute(
            "insert into providers values('mock','1',true) on conflict do nothing"
        )
    sync()


def test_personal_accounts(ready):
    a, b = register(), register()
    assert a.get("/admin/me").json()["owner"] is True
    assert a.get("/admin/models").status_code == 403
    assert a.get("/v1/models").json() == []
    assert (
        a.post(
            "/admin/keys", json=dict(name="invalid", models=["mock-video"])
        ).status_code
        == 422
    )
    assert (
        a.post(
            "/admin/connection", json=dict(method="key", api_key="lg_wrong")
        ).status_code
        == 422
    )
    bind(a)
    assert b.get("/v1/models").json() == []
    bind(b)

    def version(c):
        return c.get("/v1/models/mock-audio").json()["version"]

    assert version(a) != version(b)
    old = version(a)
    bind(a, "refresh")
    assert version(a) == old
    key = a.post(
        "/admin/keys", json=dict(name="personal audio", models=["mock-audio"])
    ).json()
    assert b.get("/admin/keys").json() == []
    assert b.delete("/admin/keys/" + key["id"]).status_code == 404
    token = TestClient(app, headers={"Authorization": "Bearer " + key["key"]})
    assert token.get("/admin/connection").status_code == 403
    assert (
        token.post(
            "/admin/keys", json=dict(name="child", models=["mock-audio"])
        ).status_code
        == 403
    )
    assert [x["id"] for x in token.get("/v1/models").json()] == ["mock-audio"]
    body = dict(
        model="mock-audio",
        mode="t2a",
        model_parameters={"text": "sample"},
        schema_version=old,
    )
    assert b.post("/v1/generations/validate", json=body).status_code == 409
    assert token.post("/v1/generations/validate", json=body).status_code == 200
    assert a.delete("/admin/connection").status_code == 200
    assert token.get("/v1/models").status_code == 401
    assert a.get("/v1/models").json() == []
    assert b.get("/v1/models").json()
    with (
        pytest.raises(Fault, match="BINDING_REQUIRED"),
        connections.client_for(a.get("/admin/me").json()["tenant_id"]),
    ):
        pass


def test_vault(tmp_path, monkeypatch):
    monkeypatch.setattr(connections, "local", tmp_path)
    monkeypatch.setattr(connections, "home", tmp_path / "test-home")
    (connections.home / ".byteartist-cli/installations").mkdir(parents=True)
    with connections.isolated("a") as p:
        d = p.directory
        path = Path(".byteartist-cli/credentials/platform/key.json")
        (d / path).parent.mkdir(parents=True)
        (d / path).write_text("synthetic-only")
        blob = connections.seal("a", p)
        assert b"synthetic-only" not in blob
    assert not d.exists()
    with connections.isolated("a", blob) as p:
        assert (p.directory / path).read_text() == "synthetic-only"
    with (
        pytest.raises(Fault, match="BINDING_MISMATCH"),
        connections.isolated("b", blob),
    ):
        pass
    with pytest.raises(InvalidToken), connections.isolated("a", b"bad"):
        pass
    with pytest.raises(Fault, match="SHARED_HOME"):
        LuminaProvider().authorize("fixture")


def test_independent_auth_commands(monkeypatch, tmp_path):
    calls = []

    def capture(args, **kw):
        calls.append((args, kw["directory"]))
        return {"saved": True}

    monkeypatch.setattr("app.providers.run_cli", capture)
    client = LuminaProvider(tmp_path)
    client.authorize(None)
    client.authorize("fixture")
    assert calls == [
        (("auth", "login-web"), tmp_path),
        (("auth", "set-api-key", "fixture"), tmp_path),
    ]


def test_reject_legacy_override(monkeypatch, tmp_path):
    value = uid()
    (tmp_path / "dev-admin").write_text(value)
    monkeypatch.setenv("LOCAL_ADMIN", "1")
    monkeypatch.setattr("app.core.local", tmp_path)
    client = TestClient(app, client=(uid("mock-client"), 1234))
    assert (
        client.post(
            "/admin/login", json=dict(username="admin", password=value)
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/admin/register", json=dict(username="admin", password=uid())
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/admin/register", json=dict(username="new", password="123")
        ).status_code
        == 422
    )


def test_authorized_client_waits_for_catalog_without_repeating_auth(
    monkeypatch, tmp_path
):
    from types import SimpleNamespace

    from app import providers

    calls = []
    clock = [0.0]
    monkeypatch.setattr(
        providers,
        "time",
        SimpleNamespace(
            monotonic=lambda: clock[0],
            sleep=lambda t: clock.__setitem__(0, clock[0] + t),
        ),
    )
    monkeypatch.setattr(
        providers,
        "cache",
        SimpleNamespace(set=lambda *a, **kw: clock[0] >= 30, eval=lambda *a: None),
    )
    monkeypatch.setattr(
        providers, "run_cli", lambda args, **kw: calls.append(args) or {"saved": True}
    )
    with pytest.raises(Fault, match="CLI_BUSY"):
        LuminaProvider().call("version")
    client = LuminaProvider(tmp_path)
    client.authorize()
    client.call("version")
    assert 150 < client.binding_wait < 170
    assert calls == [("auth", "login-web"), ("version",)]
