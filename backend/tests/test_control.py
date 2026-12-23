import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient

from app import policy
from app.api import app
from app.core import db, env, mock, one, uid
from app.jobs import claim, submit, work
from app.providers import Fault
from app.registry import sync

assert mock and env["TEST_STACK"] == "lumina-spec"
base = "/admin/control"
route = "/v1/videos/generations"
body = dict(
    model="mock-video",
    mode="text-to-video",
    prompt="control",
    resolution="480p",
    duration=3,
    aspect_ratio="16:9",
)


def control(admin):
    res = admin.get(base)
    assert res.status_code == 200
    return res.json()


def flip(admin, on):
    g = control(admin)["gate"]
    res = admin.patch(base + "/gate", json=dict(epoch=g["epoch"], enabled=on))
    assert res.status_code == 200
    return res.json()


def row(t):
    with db() as c:
        return one(c, "select * from generation_tasks where id=%s", t)


@pytest.fixture
def users(platform_admin):
    admin = platform_admin
    sync()
    client = TestClient(app, client=(uid("mock-client"), 1234))
    client.headers["X-CSRF"] = client.post(
        "/admin/register", json=dict(username=uid("m"), password=uid())
    ).json()["csrf"]
    assert client.post("/admin/connection", json={"method": "mock"}).status_code == 202
    for _ in range(100):
        if client.get("/admin/connection").json()["connected"]:
            break
        time.sleep(0.03)
    user = client.get("/admin/me").json()["id"]
    key = client.post(
        "/admin/keys", json=dict(name="test", models=["mock-video", "mock-image"])
    ).json()
    token = TestClient(app, headers={"Authorization": "Bearer " + key["key"]})

    def who():
        return next(x for x in control(admin)["users"] if x["id"] == user)

    def edit(**kw):
        payload = {
            k: v
            for k, v in who().items()
            if k
            in (
                "enabled",
                "generate",
                "api",
                "playground",
                "allowed_models",
                "daily",
                "monthly",
                "concurrency",
                "policy_version",
            )
        }
        res = admin.patch(base + "/users/" + user, json={**payload, **kw})
        assert res.status_code == 200, res.text

    try:
        yield admin, client, token, who, edit
    finally:
        if not control(admin)["gate"]["enabled"]:
            flip(admin, True)
        with db() as c:
            from app.jobs import change

            for t in c.execute(
                "select * from generation_tasks where user_id=%s and completed_at is null",
                (user,),
            ).fetchall():
                change(c, t, "FAILED", "TEST_END")


def test_channels_scope_and_owner(users):
    a, u, k, who, edit = users
    assert u.get(base).status_code == k.get(base).status_code == 403
    assert u.patch(base + "/gate", json=dict(epoch=1, enabled=False)).status_code == 403
    edit(playground=False, allowed_models=["mock-video"])
    assert not u.get("/admin/me").json()["writes"]
    assert u.post(route, json=body).status_code == 403
    assert k.post(route, json=body).status_code == 202
    assert [x["id"] for x in k.get("/v1/models").json()] == ["mock-video"]
    assert (
        u.post("/admin/keys", json=dict(name="bad", models=["mock-image"])).status_code
        == 422
    )
    edit(playground=True, api=False)
    assert k.post(route, json=body).status_code == 403
    assert u.post(route, json=body).status_code == 202
    edit(generate=False)
    assert u.post(route, json=body).status_code == 403
    edit(enabled=False)
    assert u.get("/admin/me").status_code == k.get("/v1/models").status_code == 403
    edit(enabled=True, api=True, generate=True)
    info = who()
    key = info["keys"][0]
    payload = dict(
        enabled=False,
        models=["mock-video"],
        rpm=30,
        days=1,
        policy_version=key["policy_version"],
    )
    url = base + "/users/" + info["id"] + "/keys/" + key["id"]
    assert (
        a.patch(
            url.replace(info["id"], a.get("/admin/me").json()["id"]), json=payload
        ).status_code
        == 404
    )
    assert a.patch(url, json=payload).status_code == 200
    assert k.get("/v1/models").status_code == 401
    assert a.patch(url, json=payload).status_code == 409
    assert (
        a.patch(
            url,
            json={
                **payload,
                "enabled": True,
                "policy_version": payload["policy_version"] + 1,
            },
        ).status_code
        == 200
    )
    assert k.get("/v1/models").status_code == 200
    with db() as c:
        c.execute("update api_keys set expires_at=now() where id=%s", (key["id"],))
    assert k.get("/v1/models").status_code == 401


def test_quota_atomic_and_idempotent(users):
    a, u, k, who, edit = users
    edit(daily=2, monthly=3)

    def send(i):
        return k.post(route, json=body, headers={"Idempotency-Key": str(i)})

    with ThreadPoolExecutor(5) as pool:
        rs = list(pool.map(send, range(5)))
    assert sorted(r.status_code for r in rs) == [202, 202, 429, 429, 429]
    idx = next(i for i, r in enumerate(rs) if r.status_code == 202)
    assert send(idx).json()["id"] == rs[idx].json()["id"]
    assert who()["usage"]["today"] == 2
    edit(daily=None, monthly=2)
    assert send(99).json()["error"]["code"] == "MONTHLY_LIMIT"
    flip(a, False)
    assert who()["usage"]["month"] == 0


def test_gate_epoch_queue_and_recovery(users):
    a, u, k, who, edit = users
    t = u.post(route, json=body).json()["id"]
    epoch = row(t)["gate_epoch"]
    flip(a, False)
    assert row(t)["status"] == "FAILED" and row(t)["provider_task_id"] is None
    assert not u.get("/admin/me").json()["writes"]
    assert (
        u.post("/v1/assets", files={"file": ("x.png", b"bad", "image/png")}).status_code
        == 403
    )
    assert u.post("/admin/estimate", json=body).status_code == 403
    assert k.post(route, json=body).status_code == 403
    assert k.post("/v1/generations/validate", json=body).status_code == 200
    assert (
        a.patch(base + "/gate", json=dict(enabled=True, epoch=epoch)).status_code == 409
    )
    flip(a, True)
    with db() as c:
        assert (
            policy.denial(c, dict(gate_epoch=epoch), policy.gate(c)) == "LIVE_READ_ONLY"
        )
    work(t + ":0", "submit")
    assert not row(t)["provider_task_id"]
    assert u.post(route, json=body).status_code == 202
    assert any(x["action"] == "gate.disable" for x in a.get("/admin/logs").json())


def take(t):
    for _ in range(80):
        result = claim(t + ":0", "submit")
        if result:
            return result
        time.sleep(0.03)
    pytest.fail("claim timeout")


def test_worker_gate_concurrency_and_poll(users):
    a, u, k, who, edit = users
    edit(concurrency=1)
    x, y = [u.post(route, json=body).json()["id"] for _ in range(2)]
    first = take(x)
    assert not claim(y + ":0", "submit")
    assert who()["usage"]["active"] == 1
    flip(a, False)
    submit(first)
    assert row(x)["status"] == "FAILED" and not row(x)["provider_task_id"]
    flip(a, True)
    z = k.post(route, json=body).json()["id"]
    submit(take(z))
    assert row(z)["provider_task_id"]
    flip(a, False)
    for _ in range(60):
        t = row(z)
        if t["status"] == "SUCCEEDED":
            break
        with db() as c:
            c.execute(
                "update generation_tasks set next_poll_at=now() where id=%s", (z,)
            )
        work(
            z + ":" + str(t["version"]), "poll" if t["status"] == "RUNNING" else "asset"
        )
        time.sleep(0.05)
    assert row(z)["status"] == "SUCCEEDED"
    assert k.get(route + "/" + z).status_code == 200


def test_close_fences_inflight(users):
    a, u, k, who, edit = users
    s = policy.actor_scope(u.get("/admin/me").json(), "mock-video")
    started = Event()

    def close():
        started.set()
        return flip(a, False)

    with ThreadPoolExecutor(1) as pool:
        with policy.execution(s):
            future = pool.submit(close)
            assert started.wait(2)
            time.sleep(0.1)
            assert not future.done()
        assert not future.result(timeout=5)["enabled"]
    with pytest.raises(Fault, match="LIVE_READ_ONLY"), policy.execution(s):
        pytest.fail("closed gate")


def test_approval_epoch_owner_channel_and_replay(users, monkeypatch):
    """Simulate the HTTP approval path with an isolated fake estimator only."""
    from contextlib import nullcontext
    from types import SimpleNamespace

    from app import api
    from app.core import sign

    a, u, k, who, edit = users
    info = who()
    fake = SimpleNamespace(
        health_check=lambda: sign(info["tenant_id"]),
        estimate_usage=lambda _: dict(estimate="2", available=20),
    )
    monkeypatch.setattr(api.connections, "client_for", lambda _: nullcontext(fake))
    monkeypatch.setattr(api, "mock", False)
    p = dict(model="mock-image", mode="t2i", model_parameters=dict(prompt="check"))

    def quote(target=None):
        h = {"X-Gateway-Key-Id": target} if target else {}
        res = u.post("/admin/estimate", headers=h, json=p)
        assert res.status_code == 200, res.text
        return res.json()["quote"]

    def create(q, caller=k, idem=None):
        return caller.post(
            "/v1/images/generations",
            json=p,
            headers={"X-Approval": q, "Idempotency-Key": idem or uid()},
        )

    kid = info["keys"][0]["id"]
    old = quote(kid)
    flip(a, False)
    flip(a, True)
    assert create(old).json()["error"]["code"] == "APPROVAL_MISMATCH"
    assert create(quote()).json()["error"]["code"] == "APPROVAL_MISMATCH"
    edit(playground=False)
    assert u.post("/admin/estimate", json=p).status_code == 403
    valid = quote(kid)
    idem = uid()
    res = create(valid, idem=idem)
    assert res.status_code == 202, res.text
    assert create(valid, idem=idem).json()["id"] == res.json()["id"]
    assert create(valid).json()["error"]["code"] == "QUOTE_EXPIRED"
    assert who()["usage"]["today"] == 2


def test_final_cli_guard_even_after_wait(users, monkeypatch):
    from app import providers

    a, u, k, who, edit = users
    subject = policy.actor_scope(u.get("/admin/me").json(), "mock-video")
    subject["gate_epoch"] = control(a)["gate"]["epoch"]
    calls = []
    monkeypatch.setattr(providers, "run_cli", lambda args, **kwargs: calls.append(args))
    monkeypatch.setattr(providers, "mock", False)
    client = providers.LuminaProvider()
    with policy.bind(subject):
        client.call("model", "estimate")
        flip(a, False)
        for args in [("resource", "upload"), ("model", "estimate"), ("model", "run")]:
            with pytest.raises(Fault, match="LIVE_READ_ONLY"):
                client.call(*args)
        flip(a, True)
        with pytest.raises(Fault, match="LIVE_READ_ONLY"):
            client.call("model", "run")
        client.call("version")
    assert calls == [("model", "estimate"), ("version",)]
