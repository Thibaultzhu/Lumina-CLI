import socket

import pytest

from app.core import env
from app.providers import (
    IMAGE_MODE,
    TEXT_MODE,
    Fault,
    LuminaProvider,
    identifier,
    run_cli,
)
from app.storage import resolve, save_image, store


@pytest.mark.parametrize(
    "case,code",
    [
        ("exit", "CLI_EXIT"),
        ("malformed", "CLI_JSON"),
        ("submission_timeout", "CLI_TIMEOUT"),
        ("big", "CLI_OUTPUT_LIMIT"),
        ("auth", "MCP_AUTH_EXPIRED"),
        ("business", "CLI_BUSINESS_ERROR"),
    ],
)
def test_runner(case, code):
    with pytest.raises(Fault) as caught:
        run_cli([case], 0.6, True)
    assert caught.value.code == code


def test_cli_json():
    p = LuminaProvider()
    assert p.normalize_result(run_cli(["video"], fixture=True)).video.endswith("sniff")
    r = p.normalize_result(run_cli(["task"], fixture=True))
    assert (r.task_id, r.state, r.log_id) == ("fixture", "queue", "test")
    with pytest.raises(Fault):
        p.normalize_result({"task_id": "draft", "video": "https://test"})
    assert p.normalize_result({"data": {"fail_reason": "sensitive"}}).state == "failed"


def test_map():
    p = LuminaProvider()
    body = dict(
        prompt="abc", resolution="480p", aspect_ratio="16:9", frames=97, mode=TEXT_MODE
    )
    assert "mm" not in p.inputs(body)["inputs"]
    body["mode"] = IMAGE_MODE
    assert p.inputs(body, "ba/abcdef")["inputs"]["mm"] == [
        {"type": "img", "id": "ba/abcdef", "id_type": "store_id"}
    ]
    with pytest.raises(Fault):
        p.inputs(body, "https://bad.test")
    for s in ("-h", "../file", "a;echo", "$(cmd)", "a\n"):
        with pytest.raises(Fault):
            identifier(s)


@pytest.mark.parametrize(
    "url",
    [
        "http://cdn.test/x",
        "https://127.0.0.1",
        "https://[::1]",
        "https://169.254.169.254",
        "https://evil@cdn.test",
        "https://cdn.test:443",
        "file:///tmp/a",
        "https://cdn.test/x\n",
    ],
)
def test_url(url, monkeypatch):
    monkeypatch.setitem(env, "RESULT_HOSTS", "cdn.test")
    with pytest.raises(Fault):
        resolve(url)


def test_dns(monkeypatch):
    monkeypatch.setitem(env, "RESULT_HOSTS", "cdn.test")
    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, 0, ("127.0.0.1", 443))]
    )
    with pytest.raises(Fault):
        resolve("https://cdn.test/a")
    with pytest.raises(Fault):
        store.path("../x", "a" * 24 + ".mp4")
    with pytest.raises(Fault):
        save_image("x", "../bad.png", "image/png", b"not-image")


@pytest.mark.parametrize("remaining", [None, "0", "4.999999999999999999"])
def test_balance_gate(monkeypatch, remaining):
    p = LuminaProvider()

    def run(*args):
        if args[0] == "model":
            return {"estimated_credits": "5", "per_second": False}
        return {"data": {"current_available": remaining}}

    monkeypatch.setattr(p, "call", run)
    with pytest.raises(Fault, match="QUOTA_UNCONFIRMED"):
        p.estimate_usage({"mode": TEXT_MODE, "inputs": {}})


def test_same_estimate_submit_inputs(monkeypatch):
    calls = []

    def fixture(*args):
        if args[0] == "credits":
            return {"data": {"current_available": "9.99"}}
        calls.append(args)
        if args[1] == "estimate":
            return {"estimated_credits": 5}
        return {"code": 0, "data": {"id": "upstream-test", "status": "queue"}}

    p = LuminaProvider()
    monkeypatch.setattr(p, "call", fixture)
    mapped = p.inputs(
        {
            "mode": IMAGE_MODE,
            "prompt": "test",
            "frames": 97,
            "resolution": "480p",
            "aspect_ratio": "16:9",
        },
        "ba/fixture",
    )
    assert p.estimate_usage(mapped) == {"estimate": "5", "available": "9.99"}
    assert p.submit_task(mapped).task_id == "upstream-test"
    assert calls[0][2:-1] == calls[1][2:-1]
    assert calls[1][-1] == "--no-wait"
