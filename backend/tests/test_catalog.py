"""Synthetic contracts only. CLI transport is replaced before command construction."""

import json

import pytest

from app.catalog import branch, compile_model, mapped, validate_inputs
from app.providers import Fault, LuminaProvider


@pytest.mark.parametrize("media", ["audio", "image", "video"])
def test_command(monkeypatch, media):
    p = LuminaProvider()
    calls = []
    monkeypatch.setattr(p, "call", lambda *args: calls.append(args))
    for op in ["estimate", "run"]:
        p.command(
            op, dict(model="fixture", mode="flf", media=media, inputs=dict(test=1))
        )
        args = calls[-1]
        assert ("--type" in args) == (media == "video")
        assert ("--no-wait" in args) == (op == "run")
        assert ("--" + media in args) == (op == "estimate" or media != "video")
        assert args[-1] == '{"test":1}'
    if media != "video":
        r = p.normalize_result({media + "s": ["a", "b"]})
        assert r.urls == ("a", "b") and r.media == media


def test_voice_and_language():
    spec = dict(
        properties={
            "voice_id": dict(type="string", enum=["voice-a"]),
            "language": dict(type="string", enum=["", "en", "zh-cn"]),
            "X-Api-Resource-Id": dict(type="string", enum=["fixed"]),
            "text": dict(type="string", minLength=20),
        },
        required=["voice_id", "text", "X-Api-Resource-Id"],
    )
    b = branch(
        "audio",
        "t2a",
        spec,
        {},
        "| Name | voice-a | description | English: "
        + chr(96)
        + "en"
        + chr(96)
        + " | tags |",
    )
    good = dict(voice_id="voice-a", language="en", text="a" * 20)
    assert validate_inputs(b, good) == []
    for patch in [
        dict(language="zh-cn"),
        dict(text="short"),
        dict(voice_id="missing"),
        {"X-Api-Resource-Id": "fixed"},
    ]:
        with pytest.raises(Fault):
            validate_inputs(b, {**good, **patch})


def test_workflow_identity(monkeypatch):
    p = LuminaProvider()
    wf = dict(
        stage="draft", expired=False, can_finalize=True, draft_task_id="draft-xyz"
    )
    out = dict(
        model_id="seedance-2.5",
        type="x2v",
        task_id="parent",
        video="fixture",
        draft_workflow=wf,
    )
    monkeypatch.setattr(p, "call", lambda *args: out)
    assert p.draft_id("parent", "x2v") == "draft-xyz"
    with pytest.raises(Fault):
        p.draft_id("parent", "flf")
    with pytest.raises(Fault):
        p.draft_id("other", "x2v")
    for key, x in [
        ("expired", True),
        ("stage", "final"),
        ("can_finalize", False),
        ("draft_task_id", None),
    ]:
        out["draft_workflow"] = {**wf, key: x}
        with pytest.raises(Fault):
            p.draft_id("parent", "x2v")


def test_catalog_mapping():
    spec = dict(
        type="object",
        properties=dict(mm=dict(type="array"), frames=dict(type="integer", default=97)),
        required=[],
    )
    v = dict(
        type="x2v",
        task_type="r2v",
        version_id="v1",
        name="Fixture",
        schema=dict(
            config_schemas=[
                dict(name="frames", props=dict(min=97, max=361)),
                dict(name="mm", props=dict(required=True, img=dict(max=1))),
            ]
        ),
    )
    item = dict(model_id="test", variants=[v])
    fence = chr(96) * 3
    skill = (
        "## Type: "
        + chr(96)
        + "x2v"
        + chr(96)
        + "\n"
        + fence
        + "json\n"
        + json.dumps(spec)
        + "\n"
        + fence
    )
    _, _, s = compile_model("video", item, [item], skill)
    b = s["branches"]["x2v"]
    p = dict(mode="x2v", model_parameters=b["example"])
    assert validate_inputs(b, b["example"]) == ["ast_img"]
    assets = {"ast_img": dict(width=512, height=512, mime="image/png", bytes=1024)}
    assert mapped(s, p, assets, {"ast_img": "ba/example"})["inputs"]["mm"] == [
        dict(id_type="store_id", id="ba/example", type="img")
    ]
    for bad in [
        dict(frames=96),
        dict(frames=True),
        dict(mm=["https://example.invalid"]),
        dict(mm=[]),
        dict(mm=[{}]),
    ]:
        with pytest.raises(Fault):
            validate_inputs(b, {**b["example"], **bad})


def test_read_only(monkeypatch):
    monkeypatch.delenv("LIVE_WRITES", raising=False)
    monkeypatch.setattr(
        "app.providers.run_cli", lambda *args: pytest.fail("CLI invoked")
    )
    for args in [("model", "run"), ("resource", "upload"), ("model", "estimate")]:
        with pytest.raises(Fault, match="LIVE_READ_ONLY"):
            LuminaProvider().call(*args)


def test_image_dimensions():
    props = {
        "area_enums": [{"value": "auto"}],
        "min_dimension": 512,
        "max_dimension": 3840,
        "size_modes": ["dimensions", "area"],
        "rules": {"dimension_multiple_of": 16, "min_total_pixels": 655360},
    }
    spec = {
        "properties": {"size": {"type": "string", "default": "auto"}},
        "required": ["size"],
    }
    b = branch(
        "image", "t2i", spec, {"schema": {"inputs": [{"name": "size", "props": props}]}}
    )
    for size in ("auto", "1024x1024"):
        validate_inputs(b, {"size": size})
    for size in ("small", "512x512", "1025x1024", "9999x9999"):
        with pytest.raises(Fault):
            validate_inputs(b, {"size": size})
