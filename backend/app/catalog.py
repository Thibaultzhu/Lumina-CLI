"""Compile only public input contracts. Never snapshot signed URLs or account profiles."""

import json
import math
import re
from copy import deepcopy

from .providers import IDS, IMAGE_MODE, TEXT_MODE, Fault, identifier

MEDIA = {"video": "videos", "image": "images", "audio": "audio"}
ASSETS = {"img", "first_prompt_pic", "last_prompt_pic", "mm"}
TYPES = {
    "string": (str,),
    "integer": (int,),
    "number": (float, int),
    "boolean": (bool,),
    "array": (list,),
}
tick = chr(96)


def contracts(skill):
    section = ""
    result = {}
    for block in re.split(
        r"^## Type: " + tick + "([^" + tick + "]+)" + tick, skill, flags=re.M
    ):
        if re.fullmatch(r"[a-z0-9_]+", block):
            section = block
            continue
        for data in re.findall(tick * 3 + r"json\s*\n(.*?)\n" + tick * 3, block, re.S):
            obj = json.loads(data)
            if obj.get("type") == "object" and "properties" in obj:
                result.setdefault(section, []).append(obj)
    return result


def voices(skill, ids):
    result = {}
    for row in skill.splitlines():
        cells = [x.strip() for x in row.split("|")]
        if len(cells) >= 6 and cells[2] in ids:
            result[cells[2]] = dict(
                name=cells[1],
                languages=re.findall(tick + "([^" + tick + "]+)" + tick, cells[4]),
            )
    if set(result) != set(ids) or not ids:
        raise Fault("VOICE_SCHEMA_CHANGED")
    return result


def branch(kind, mode, spec, detail, skill="", shape="", task=""):
    fields = deepcopy(spec["properties"])
    required = list(spec.get("required", []))
    schema = detail.get("schema") or {}
    controls = {
        x["name"]: x.get("props") or {}
        for group in ("inputs", "config_schemas", "advance_config_schemas")
        for x in schema.get(group, [])
    }
    for x in schema.get("config_schemas", []):
        if x.get("internal_name") in ASSETS:
            controls[x["internal_name"]] = x.get("props") or {}
    if mode == "t2i":
        fields.pop("img", None)
    if task == "t2v":
        fields.pop("mm", None)
    if mode in ("i2i", "i2v"):
        required.append("img")
    if (
        shape == "image"
        or mode in ("edit", "ev", "motion")
        or controls.get("mm", {}).get("required")
    ):
        required.append("mm")
    fixed = {}
    reason = ""
    example = {}
    for name, f in fields.items():
        t = f.get("type")
        if (
            t == "integer"
            and "enum" in f
            and all(isinstance(i, str) and i.isdecimal() for i in f["enum"])
        ):
            f["enum"] = [int(i) for i in f["enum"]]
        if (
            t not in TYPES
            or t == "array"
            and name not in ASSETS
            or name in ("draft_task_id", "unlimited")
            or re.search(r"https?://", json.dumps(f))
        ):
            reason = "未知字段结构 " + name
        props = controls.get(name, {})
        if name == "size" and "area_enums" in props:
            f["sizes"] = [i["value"] for i in props["area_enums"]]
            f["dimensions"] = {
                k: props[k]
                for k in ("min_dimension", "max_dimension", "rules", "size_modes")
                if k in props
            }
        if t == "string" and props.get("max_length", 0) > 0:
            f.setdefault("maxLength", props["max_length"])
        if t in ("integer", "number") and props.get("step"):
            f["step"] = props["step"]
        if name in ASSETS:
            f["asset"] = True
            f["constraints"] = props or f.get("x-constraints", {})
            if name == "mm":
                f["accept"] = (
                    ["audio"]
                    if kind == "audio"
                    else (
                        ["img", "video"]
                        if mode == "motion"
                        else ["video"]
                        if mode in ("edit", "ev")
                        else ["img"]
                    )
                )
            else:
                f["accept"] = ["img"]
            if name == "mm" and mode == "x2v" and props:
                f["accept"] = [
                    k
                    for k in ("img", "video", "audio")
                    if (props.get(k) or {}).get("max", 0) > 0
                ]
                if not f["accept"]:
                    reason = "缺少媒体类型"
            if name in required:
                ids = [
                    "ast_" + k
                    for k in (f["accept"] if mode == "motion" else f["accept"][:1])
                ]
                example[name] = ids if t == "array" else ids[0]
        elif name == "X-Api-Resource-Id" and len(f.get("enum", [])) == 1:
            fixed[name] = f["enum"][0]
        elif name == "draft":
            fixed[name] = False
        elif name == "draft_parent":
            example[name] = "vid_<approved_draft>"
        elif name == "voice_id":
            f["voices"] = voices(skill, f.get("enum", []))
            example[name] = "<select_voice_id>"
        elif name in ("prompt", "text"):
            example[name] = "A red paper boat drifting across a quiet lake."
        elif name in required or "default" in f:
            example[name] = f.get("default", f.get("enum", [None])[0])
            if example[name] is None:
                reason = "缺少必填字段示例 " + name
        if t in ("number", "integer"):
            for a, b in [("min", "minimum"), ("max", "maximum")]:
                if type(props.get(a)) in (float, int):
                    f.setdefault(b, props[a])
    if not fields or set(required) - fields.keys():
        reason = "缺少已声明字段"
    if detail.get("disable_cli"):
        reason = "CLI 已禁用"
    if mode not in (
        "t2i",
        "i2i",
        "x2v",
        "flf",
        "edit",
        "ev",
        "i2v",
        "t2i2v",
        "motion",
        "ta2a",
        "t2a",
    ):
        reason = "未识别模式"
    return dict(
        type=mode,
        shape=shape,
        task_type=task,
        version_id=detail.get("version_id"),
        model_version=detail.get("model_version"),
        fields=fields,
        required=sorted(set(required)),
        fixed=fixed,
        example=example,
        reason=reason,
        billing="per_second" if mode == "ta2a" else "estimate",
    )


def compile_model(kind, item, detail, skill):
    mid = identifier(item["model_id"])
    d = detail[0] if isinstance(detail, list) else detail
    if str(d.get("model_id", d.get("id"))) != mid:
        raise Fault("MODEL_MISMATCH")
    docs = contracts(skill)
    branches = {}
    if kind == "video" and "modes" in d:
        for entry in d["modes"]:
            mode = entry["type"]
            for v in entry["variants"]:
                spec = v["input_schema"]
                if spec not in docs[mode]:
                    raise Fault("SKILL_MISMATCH")
                shape = v["input_shape"]
                b = branch(kind, mode, spec, d, skill, shape)
                label = mode + "-" + shape
                branches[label] = b
                if "draft_input_schema" in v:
                    draft, final = v["draft_input_schema"], v["final_input_schema"]
                    if (
                        draft not in docs[mode]
                        or final not in docs[mode]
                        or "draft_task_id" not in final["required"]
                        or draft["properties"]["resolution"]["enum"] != ["480p"]
                    ):
                        raise Fault("WORKFLOW_CHANGED")
                    preview = branch(kind, mode, draft, d, skill, shape)
                    preview["fixed"]["draft"] = True
                    preview["fields"]["draft"]["default"] = True
                    preview["workflow"] = {
                        "reason": "480p 草稿，须单独审批。查看后才能另行申请定稿。"
                    }
                    branches[label + "-draft"] = preview
                    final = deepcopy(final)
                    final["properties"]["draft_parent"] = final["properties"].pop(
                        "draft_task_id"
                    )
                    final["required"] = [
                        "draft_parent" if n == "draft_task_id" else n
                        for n in final["required"]
                    ]
                    finish = branch(kind, mode, final, d, skill)
                    finish["example"].pop("resolution", None)
                    finish["workflow"] = {
                        "parent": label + "-draft",
                        "reason": "需填写已查看的本地草稿任务 ID，定稿将独立估算与审批。",
                    }
                    branches[label + "-final"] = finish
    elif kind == "video":
        for listed in item["variants"]:
            mode = listed["type"]
            task = listed["task_type"]
            v = next(
                x for x in d["variants"] if x["type"] == mode and x["task_type"] == task
            )
            if listed.get("version_id") != v.get("version_id"):
                raise Fault("VERSION_MISMATCH")
            b = branch(kind, mode, docs[mode][0], v, skill, task=task)
            if listed.get("disable_cli"):
                b["reason"] = "CLI 已禁用"
            branches[mode] = b
    else:
        modes = d["inference_types"] if kind == "image" else [d["inference_type"]]
        for mode in modes:
            branches[mode] = branch(kind, mode, docs[""][0], d, skill)
    if not branches:
        raise Fault("EMPTY_SCHEMA")
    alias = "seedance-mini" if mid == IDS[TEXT_MODE] else mid
    schema = dict(
        media=kind,
        upstream_id=mid,
        endpoint="/v1/" + MEDIA[kind] + "/generations",
        branches=branches,
        default_mode=next(
            (n for n in ("x2v", "x2v-text", "t2i") if n in branches),
            next(iter(branches)),
        ),
        options={},
        scenarios=["success"],
    )
    if alias == "seedance-mini":
        f = branches["x2v"]["fields"]
        schema.update(
            max_prompt=1200,
            options=dict(
                mode=[TEXT_MODE, IMAGE_MODE],
                frames=[97, 121],
                resolution=f["resolution"]["enum"],
                aspect_ratio=f["aspect_ratio"]["enum"],
            ),
        )
    name = item.get("name") or item["variants"][0]["name"]
    if re.search(r"(?i)(https?://|x-aip-token|x-signature=)", json.dumps(schema)):
        raise Fault("SENSITIVE_METADATA")
    return alias, name, schema


def mock_models(provider):
    alias, name, _, s = provider.get_model_schema()
    s.update(
        media="video", upstream_id=alias, endpoint="/v1/videos/generations", branches={}
    )
    yield alias, name, s
    for k, mode, key in [("image", "t2i", "prompt"), ("audio", "t2a", "text")]:
        mid = "mock-" + k
        spec = dict(
            properties={key: dict(type="string", minLength=1, maxLength=500)},
            required=[key],
        )
        if k == "image":
            spec["properties"]["count"] = dict(
                type="integer", minimum=1, maximum=3, default=1
            )
        yield (
            mid,
            "Mock " + k,
            dict(
                media=k,
                upstream_id=mid,
                endpoint="/v1/" + MEDIA[k] + "/generations",
                branches={mode: branch(k, mode, spec, {})},
                options={},
                scenarios=["success"],
            ),
        )


def validate_inputs(b, values):
    if b["reason"]:
        raise Fault("UNSUPPORTED_WORKFLOW")
    fields = b["fields"]
    if values.keys() - fields.keys() or values.keys() & b["fixed"].keys():
        raise Fault("UNSUPPORTED_PARAMETER")
    data = {**b["fixed"], **values}
    if set(b["required"]) - data.keys():
        raise Fault("MISSING_PARAMETER")
    assets = []
    for n, x in data.items():
        f = fields[n]
        if type(x) not in TYPES[f["type"]] or "enum" in f and x not in f["enum"]:
            raise Fault("INVALID_PARAMETER")
        if type(x) in (int, float) and (
            abs(x) > 1e18
            or not math.isfinite(x)
            or not f.get("minimum", -1e18) <= x <= f.get("maximum", 1e18)
        ):
            raise Fault("OUT_OF_RANGE")
        if isinstance(x, str) and (
            "\x00" in x
            or n in b["required"]
            and not x.strip()
            or not f.get("minLength", 0) <= len(x) <= f.get("maxLength", 16000)
        ):
            raise Fault("INVALID_TEXT")
        if "step" in f:
            steps = (x - f.get("minimum", 0)) / f["step"]
            if abs(steps - round(steps)) > 1e-7:
                raise Fault("INVALID_STEP")
        if "sizes" in f and x not in f["sizes"]:
            d = f["dimensions"]
            rules = d.get("rules", {})
            if "dimensions" not in d["size_modes"] or not re.fullmatch(
                "[1-9][0-9]{0,5}x[1-9][0-9]{0,5}", x
            ):
                raise Fault("INVALID_SIZE")
            w, h = map(int, x.split("x"))
            if any(
                i % rules.get("dimension_multiple_of", 1)
                or not d["min_dimension"] <= i <= d["max_dimension"]
                for i in (w, h)
            ) or not rules.get("min_total_pixels", 1) <= w * h <= rules.get(
                "max_total_pixels", 1e12
            ):
                raise Fault("INVALID_SIZE")
        if f.get("asset"):
            ids = x if isinstance(x, list) else [x]
            if not 1 <= len(ids) <= 32 or any(
                not isinstance(i, str) or not i.startswith("ast_") for i in ids
            ):
                raise Fault("INVALID_ASSET")
            assets.extend(ids)
    if (
        "voice_id" in data
        and data.get("language")
        and data["language"]
        not in fields["voice_id"]["voices"][data["voice_id"]]["languages"]
    ):
        raise Fault("VOICE_LANGUAGE")
    if (
        data.get("background") == "transparent"
        and data.get("output_format", "png") != "png"
    ):
        raise Fault("TRANSPARENCY_REQUIRES_PNG")
    if data.get("min_ratio", 0) > data.get("max_ratio", 1e18):
        raise Fault("INVALID_RATIO")
    if len(assets) > 32:
        raise Fault("TOO_MANY_ASSETS")
    return assets


def mapped(schema, p, assets, stores=None):
    b = schema["branches"][p["mode"]]
    data = {**b["fixed"], **p["model_parameters"]}
    for name, x in list(data.items()):
        f = b["fields"][name]
        if not f.get("asset"):
            continue
        result = []
        counts = {}
        times = {}
        for aid in x if isinstance(x, list) else [x]:
            a = assets[aid]
            k = a["mime"].split("/")[0]
            if k == "image":
                k = "img"
            if k not in f["accept"]:
                raise Fault("WRONG_MEDIA")
            counts[k] = counts.get(k, 0) + 1
            limits = f["constraints"].get(k, f["constraints"])
            w, h = a["width"], a["height"]
            seconds = a.get("duration_s") or 0
            times[k] = times.get(k, 0) + seconds
            if (
                counts[k] > limits.get("max", 32)
                or a["bytes"] > limits.get("max_per_size", 1e10)
                or not limits.get("min_time", 0)
                <= seconds
                <= limits.get("max_time", 1e10)
                or times[k] > limits.get("max_total_time", 1e10)
            ):
                raise Fault("ASSET_LIMIT")
            formats = limits.get("formats")
            if formats and not set(formats).intersection(
                {
                    "image/jpeg": ["jpeg", "jpg"],
                    "image/png": ["png"],
                    "video/mp4": ["mp4"],
                    "audio/mpeg": ["mp3"],
                    "audio/wav": ["wav"],
                    "audio/x-wav": ["wav"],
                }.get(a["mime"], [])
            ):
                raise Fault("ASSET_FORMAT")
            if h and (
                min(w, h) < limits.get("min_dimension", 0)
                or max(w, h) > limits.get("max_dimension", 1e9)
                or not limits.get("min_aspect_ratio", 0)
                <= w / h
                <= limits.get("max_aspect_ratio", 1e9)
            ):
                raise Fault("ASSET_DIMENSIONS")
            sid = identifier(stores[aid], True) if stores else aid
            result.append(
                dict(type=k, id_type="store_id", id=sid) if name == "mm" else sid
            )
        if b["type"] == "motion" and counts != {"video": 1, "img": 1}:
            raise Fault("MOTION_PAIR")
        data[name] = result if isinstance(x, list) else result[0]
    return dict(
        media=schema["media"], model=schema["upstream_id"], mode=b["type"], inputs=data
    )


def request_contract(model):
    """OpenAPI 3.1 request body built from the same version the worker will use."""
    choices = []
    examples = {}
    for label, b in model["schema"]["branches"].items():
        if b["reason"]:
            continue
        fields = {}
        for key, field in b["fields"].items():
            if key in b["fixed"]:
                continue
            props = {
                k: v
                for k, v in field.items()
                if k
                in (
                    "type",
                    "description",
                    "minimum",
                    "maximum",
                    "enum",
                    "default",
                    "minLength",
                    "maxLength",
                    "items",
                )
            }
            if field.get("asset"):
                ref = {"type": "string", "pattern": "^ast_"}
                if props["type"] == "array":
                    props.update(items=ref, minItems=1, maxItems=32)
                else:
                    props.update(ref)
                props["x-accepted-media"] = field["accept"]
                props["x-constraints"] = field["constraints"]
            if "voices" in field:
                props["x-voices"] = field["voices"]
            if "sizes" in field:
                props["x-sizes"] = field["sizes"]
            if "dimensions" in field:
                props["x-dimensions"] = field["dimensions"]
            if "step" in field:
                props["multipleOf"] = field["step"]
            fields[key] = props
        values = {
            "model": model["id"],
            "mode": label,
            "schema_version": model["version"],
        }
        examples[label] = {"value": {**values, "model_parameters": b["example"]}}
        properties = {k: {"type": "string", "const": v} for k, v in values.items()}
        properties["model_parameters"] = {
            "type": "object",
            "additionalProperties": False,
            "properties": fields,
            "required": [n for n in b["required"] if n in fields],
        }
        choices.append(
            {
                "title": label,
                "type": "object",
                "additionalProperties": False,
                "properties": properties,
                "required": list(properties),
                "x-billing": b["billing"],
                "x-fixed": b["fixed"],
            }
        )
    if not choices:
        raise Fault("NO_DYNAMIC_CONTRACT")
    return {"schema": {"oneOf": choices}, "examples": examples}
