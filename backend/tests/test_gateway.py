"""Only run via scripts/test.sh on a separate PG/Redis compose project."""

import concurrent.futures
import json
import secrets
import subprocess
import sys
import time
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api import app, ready
from app.core import cache, db, env, mock, one, uid
from app.jobs import change, claim, dispatch, recover, work
from app.registry import create_user, sync

assert (
    mock
    and env["TEST_STACK"] == "lumina-spec"
    and env["PG_PORT"] == "25432"
    and env["REDIS_PORT"] == "26379"
)
route = "/v1/videos/generations"
body = dict(
    model="mock-video",
    mode="text-to-video",
    prompt="private-drift",
    resolution="480p",
    duration=3,
    aspect_ratio="16:9",
)


@pytest.fixture(scope="module")
def accounts():
    clients = []
    for role in ("admin", "user"):
        pw = secrets.token_hex(16)
        user = uid("test")
        with db() as c:
            c.execute(
                "insert into providers values('mock','1',true) on conflict do nothing"
            )
            create_user(c, user, pw, user, role)
        client = TestClient(app)
        res = client.post("/admin/login", json=dict(username=user, password=pw))
        assert res.status_code == 200
        client.headers["X-CSRF"] = res.json()["csrf"]
        clients.append(client)
    sync()
    return clients


def make(a, **extra):
    res = a.post(route, json={**body, **extra})
    assert res.status_code == 202, res.text
    return res.json()["id"]


def state(tid):
    with db() as c:
        return one(c, "select * from generation_tasks where id=%s", tid)


def tick(tid):
    with db() as c:
        c.execute("update generation_tasks set next_poll_at=now() where id=%s", (tid,))
        c.execute("update outbox_events set due=now() where task_id=%s", (tid,))
    dispatch()
    for q in ("submit", "poll", "asset"):
        for _ in range(cache.llen(q)):
            msg = cache.lpop(q)
            if msg.startswith(tid):
                work(msg, q)
                return


def finish(tid, want):
    for _ in range(35):
        tick(tid)
        if state(tid)["status"] == want:
            return
        time.sleep(0.08)
    assert state(tid)["status"] == want


def test_keys(accounts):
    a, b = accounts
    assert b.get("/admin/keys").status_code == 403
    assert (
        TestClient(app)
        .get("/v1/models", headers={"Authorization": "Bearer fake"})
        .status_code
        == 401
    )
    assert a.post("/admin/keys", json=dict(name="bad", models=["x"])).status_code == 422
    k = a.post(
        "/admin/keys", json=dict(name="spec", models=["mock-video"], rpm=1)
    ).json()
    assert k["key"] not in a.get("/admin/keys").text
    token = TestClient(app, headers={"Authorization": "Bearer " + k["key"]})
    assert token.get("/v1/models").status_code == 200
    r = token.get("/v1/models")
    assert r.status_code == 429 and r.headers["Retry-After"] == "60"
    assert a.delete("/admin/keys/" + k["id"]).status_code == 200
    assert token.get("/v1/models").status_code == 401
    assert a.post("/admin/logout", headers={"X-CSRF": "wrong"}).status_code == 403
    assert a.get("/metrics").status_code == 200
    assert b.get("/metrics").status_code == 403


def test_schema(accounts):
    a, b = accounts
    for changes in [
        dict(mode="x2v"),
        dict(model_parameters={"x": 1}),
        dict(duration=9),
        dict(webhook="https://example.com"),
        dict(mode="image-to-video"),
        dict(resolution="480p;ls"),
    ]:
        assert a.post(route, json={**body, **changes}).status_code == 422
    assert a.post(route, json={**body, "schema_version": "old"}).status_code == 409
    assert a.post(route, content="a" * 65537).status_code == 413
    assert (
        a.get("/admin/me", headers={"origin": "https://evil.example"}).status_code
        == 403
    )


def test_parallel_idempotency_delivery(accounts):
    a, b = accounts
    h = {"Idempotency-Key": uid()}

    def post(_):
        return a.post(route, json=body, headers=h).json()["id"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(post, range(6)))
    assert len(set(ids)) == 1
    tid = ids[0]
    assert a.post(route, json={**body, "prompt": "other"}, headers=h).status_code == 409
    assert b.get(route + "/" + tid).status_code == 404
    assert tid not in b.get(route).text
    assert "private-drift" not in str(state(tid))
    with db() as c:
        assert one(c, "select * from outbox_events where task_id=%s", tid)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(lambda _: work(tid + ":0", "submit"), range(5)))
    finish(tid, "SUCCEEDED")
    t = a.get(route + "/" + tid).json()
    assert sum(e["status"] == "SUBMITTING" for e in t["events"]) == 1
    url = t["output"]["url"]
    assert a.get(url).content[4:8] == b"ftyp"
    assert a.get(url + "a").status_code == 403
    assert "attachment" in a.get(url + "&download=true").headers["content-disposition"]
    assert a.get(url.split("?")[0] + "?expires=1&sig=abcd").status_code == 403
    assert a.get(url, headers={"Range": "bytes=0-15"}).status_code == 206
    assert a.get("/v1/usage").json()["succeeded"] >= 1
    assert tid in a.get("/admin/logs").text


def test_i2v(accounts):
    a, b = accounts
    buf = BytesIO()
    Image.new("RGB", (200, 128)).save(buf, "PNG")

    def upload(name, mime):
        return a.post("/v1/assets", files={"file": (name, buf.getvalue(), mime)})

    assert upload("../x.png", "image/png").status_code == 422
    assert upload("x.jpg", "image/jpeg").status_code == 422
    aid = upload("test.png", "image/png").json()["id"]
    assert b.get("/v1/assets/" + aid).status_code == 404
    p = {**body, "mode": "image-to-video", "reference_assets": [aid]}
    assert b.post(route, json=p).status_code == 404
    t = make(a, **p)
    finish(t, "SUCCEEDED")
    with db() as c:
        assert one(c, "select store_id from media_assets where id=%s", aid)["store_id"]


@pytest.mark.parametrize(
    "scenario,want",
    [
        ("queued", "SUCCEEDED"),
        ("failed", "FAILED"),
        ("policy", "FAILED"),
        ("rate_limit", "FAILED"),
        ("invalid_credentials", "FAILED"),
        ("upload_failure", "FAILED"),
        ("download_once", "SUCCEEDED"),
        ("download_failure", "DOWNLOAD_FAILED"),
        ("query_timeout", "REVIEW"),
        ("submission_timeout", "SUBMISSION_UNKNOWN"),
        ("malformed", "SUBMISSION_UNKNOWN"),
        ("exit", "SUBMISSION_UNKNOWN"),
    ],
)
def test_scenarios(accounts, scenario, want):
    a = accounts[0]
    t = make(a, scenario=scenario)
    finish(t, want)
    before = state(t)
    work(t + ":0", "submit")
    assert state(t)["version"] == before["version"]
    assert (
        sum(
            e["status"] == "SUBMITTING" for e in a.get(route + "/" + t).json()["events"]
        )
        <= 1
    )
    if want == "SUBMISSION_UNKNOWN":
        assert (
            a.post(
                "/admin/tasks/" + t + "/review", json={"action": "close"}
            ).status_code
            == 200
        )
    if want == "REVIEW":
        with db() as c:
            change(c, before, "FAILED", "TEST_REVIEW_RESOLVED")
    if want == "DOWNLOAD_FAILED":
        assert (
            a.post(
                "/admin/tasks/" + t + "/review", json={"action": "retry_download"}
            ).status_code
            == 200
        )
        finish(t, want)
        assert state(t)["provider_task_id"] == before["provider_task_id"]


def test_crash_boundary(accounts):
    a = accounts[0]
    tid = make(a)
    time.sleep(1.1)
    t = claim(tid + ":0", "submit")
    with db() as c:
        change(c, t, "SUBMITTING", hold=True)
        c.execute(
            "update generation_tasks set lease=now()-interval '1 minute' where id=%s",
            (tid,),
        )
        recover(c)
    assert state(tid)["status"] == "SUBMISSION_UNKNOWN"
    assert (
        a.post("/admin/tasks/" + tid + "/review", json={"action": "close"}).status_code
        == 200
    )


def test_restart_and_outage(accounts):
    tid = make(accounts[0])
    compose = [
        "docker",
        "compose",
        "-p",
        "lumina-spec",
        "-f",
        "docker-compose.infra.yml",
    ]
    subprocess.run(compose + ["stop", "redis"], check=True)
    try:
        with db() as c:
            assert one(c, "select * from outbox_events where task_id=%s", tid)
        assert not json.loads(ready().body)["redis"]
    finally:
        subprocess.run(compose + ["up", "-d", "--wait", "redis"], check=True)

    def worker():
        return subprocess.Popen(
            [sys.executable, "-m", "app.jobs", "poll"], stdout=subprocess.DEVNULL
        )

    finish(tid, "RUNNING")
    old = state(tid)["provider_task_id"]
    p = worker()
    try:
        for _ in range(60):
            dispatch()
            if state(tid)["polls"] == 1:
                break
            time.sleep(0.08)
        assert state(tid)["polls"] == 1
    finally:
        p.terminate()
        p.wait()
    p = worker()
    try:
        for _ in range(60):
            dispatch()
            if state(tid)["status"] == "DOWNLOADING":
                break
            time.sleep(0.12)
        assert state(tid)["status"] == "DOWNLOADING"
    finally:
        p.terminate()
        p.wait()
    finish(tid, "SUCCEEDED")
    assert state(tid)["provider_task_id"] == old


def test_no_replay_after_real_process_exit(accounts):
    a = accounts[0]
    tid = make(a)
    time.sleep(1.05)
    process = subprocess.run(
        [
            sys.executable,
            "-c",
            """
from app.jobs import claim,move
import os,sys
t=claim(sys.argv[1]+':0','submit')
assert t
move(t,'SUBMITTING',hold=True)
os._exit(17)
""",
            tid,
        ]
    )
    assert process.returncode == 17
    with db() as c:
        c.execute(
            "update generation_tasks set lease=now()-interval '1 second' where id=%s",
            (tid,),
        )
        recover(c)
    work(tid + ":0", "submit")
    assert state(tid)["status"] == "SUBMISSION_UNKNOWN"
    assert (
        a.post("/admin/tasks/" + tid + "/review", json={"action": "close"}).status_code
        == 200
    )


def test_key_revoked_before_dispatch(accounts):
    a = accounts[0]
    k = a.post("/admin/keys", json={"name": "revoke", "models": ["mock-video"]}).json()
    client = TestClient(app, headers={"Authorization": "Bearer " + k["key"]})
    tid = make(client)
    assert a.delete("/admin/keys/" + k["id"]).status_code == 200
    finish(tid, "FAILED")
    assert (
        not state(tid)["provider_task_id"]
        and state(tid)["error_code"] == "ACCESS_CHANGED"
    )


def test_bad_login_and_closed_access(accounts):
    a = accounts[0]
    assert (
        TestClient(app)
        .post("/admin/login", json=dict(username="absent", password="test"))
        .status_code
        == 401
    )
    assert a.get("/unknown").json()["error"]["code"] == "Not Found"
    assert a.get("/admin/provider").json()["mode"] == "mock"
    assert a.get("/v1/models/mock-video").json()["enabled"]
    assert a.post("/admin/estimate", json=body).status_code == 422
    assert (
        a.patch(
            "/admin/settings", json=dict(rpm=250, active_limit=3, retention=3)
        ).status_code
        == 200
    )
    assert a.get("/admin/me").json()["settings"]["retention"] == 3


def test_openapi_contract():
    schema = app.openapi()
    create = schema["paths"][route]["post"]
    assert create["responses"]["202"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/Video")
    assert create["responses"]["422"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/ErrorResponse")
    public = schema["components"]["schemas"]["PublicInput"]["properties"]
    assert "prompt" not in public and "provider_task_id" not in public


@pytest.mark.parametrize(
    "kind,field,mode_name,count,mime",
    [("image", "prompt", "t2i", 2, "image/png"), ("audio", "text", "t2a", 1, "audio/")],
)
def test_dynamic_delivery(accounts, kind, field, mode_name, count, mime):
    a, b = accounts
    model = "mock-" + kind
    info = a.get("/v1/models/" + model).json()
    endpoint = info["schema"]["endpoint"]
    params = {field: "Private local synthetic media."}
    if kind == "image":
        params["count"] = count
    payload = dict(
        model=model,
        mode=mode_name,
        schema_version=info["version"],
        model_parameters=params,
    )
    check = "/v1/generations/validate"
    assert a.post(check, json=payload).json()["submitted"] is False
    assert (
        a.post(
            check, json={**payload, "model_parameters": {**params, "extra": True}}
        ).status_code
        == 422
    )
    assert a.post(route, json=payload).status_code == 422
    res = a.post(endpoint, json=payload)
    assert res.status_code == 202, res.text
    tid = res.json()["id"]
    assert params[field] not in str(state(tid))
    finish(tid, "SUCCEEDED")
    generic = "/v1/generations/" + tid
    t = a.get(generic).json()
    assert b.get(generic).status_code == 404
    assert a.get(route + "/" + tid).status_code == 404
    assert t["media"] == kind and len(t["output"]["urls"]) == count
    for url in t["output"]["urls"]:
        r = a.get(url)
        assert r.status_code == 200 and r.headers["content-type"].startswith(mime)
    assert a.get(t["output"]["url"].replace("index=0", "index=1")).status_code == 403
    key = a.post(
        "/admin/keys", json=dict(name="video only", models=["mock-video"])
    ).json()
    token = TestClient(app, headers={"Authorization": "Bearer " + key["key"]})
    assert token.get(generic).status_code == 404
    assert tid not in token.get("/v1/generations").text
    assert token.post(check, json=payload).status_code == 422
    assert token.get("/v1/models/" + model).status_code == 404


def test_sync_snapshot_preserves_switch(accounts, monkeypatch, platform_admin):
    from app import registry

    a = platform_admin
    route = "/admin/models/mock-image"
    assert accounts[0].patch(route + "?enabled=false").status_code == 403
    assert a.patch(route + "?enabled=false").status_code == 200
    try:
        sync()
        assert a.get("/v1/models/mock-image").status_code == 404
        versions = a.get(route + "/versions").json()
        assert versions
        with monkeypatch.context() as patch:
            patch.setattr(
                registry, "discover", lambda: (_ for _ in ()).throw(RuntimeError())
            )
            with pytest.raises(RuntimeError):
                sync()
        assert a.get(route + "/versions").json() == versions
    finally:
        a.patch(route + "?enabled=true")


def test_generated_openapi(accounts):
    a, _ = accounts
    m = a.get("/v1/models/mock-image").json()
    spec = a.get("/v1/models/mock-image/openapi.json").json()
    operation = spec["paths"][m["schema"]["endpoint"]]["post"]
    body = operation["requestBody"]["content"]["application/json"]
    assert body["schema"]["oneOf"][0]["properties"]["model"]["const"] == m["id"]
    example = body["examples"]["t2i"]["value"]
    assert example["schema_version"] == m["version"]
    assert a.post("/v1/generations/validate", json=example).status_code == 200
