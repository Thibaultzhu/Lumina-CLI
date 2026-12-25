"""Local snapshot contract checks. No network calls to Lumina, no media uploads."""

from collections import Counter
from pathlib import Path

from app.catalog import MEDIA, mapped, validate_inputs
from app.core import canonical, db, mock

assert not mock
with db() as c:
    rows = c.execute("""select m.id,m.version,m.name,s.normalized as schema from models m
        join model_schema_versions s on s.model_id=m.id and s.version=m.version
        where listed order by m.name,m.id""").fetchall()
    print(
        "Existing Live tasks",
        c.execute(
            "select media,status,count(*) from generation_tasks group by media,status"
        ).fetchall(),
    )
assets = {}
for kind, mime in [
    ("img", "image/png"),
    ("video", "video/mp4"),
    ("audio", "audio/wav"),
]:
    assets["ast_" + kind] = {
        "mime": mime,
        "width": 960,
        "height": 540,
        "bytes": 4096,
        "duration_s": 6 if kind != "img" else None,
    }
stores = {k: "ba/fixture-" + k for k in assets}
report = [
    "# Lumina 账号模型覆盖矩阵",
    "",
    "**简体中文** · [English](en/MODEL_COVERAGE.md)",
    "",
    "从本机当前 Live 快照生成。每个条目按目录 ID 计数，同名不同 ID 分列。Schema 版本用于钉住网关请求。标准、草稿和定稿分别列出，定稿只校验本地父任务占位字段。以下检查使用合成素材元数据和目录中的音色选项，不调用上游。真实结果仅见历史两条 Mini 视频。",
    "",
]
for media in MEDIA:
    items = [r for r in rows if r["schema"]["media"] == media]
    report.extend(
        [
            "## " + media,
            "",
            "|模型|Gateway ID|上游 ID|分支|上游 version_id|快照版本|本地校验|限制|",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    counts = Counter()
    for row in items:
        s = row["schema"]
        assert "https://" not in canonical(s)
        notes = set()
        ok = []
        for label, b in s["branches"].items():
            if b["reason"]:
                notes.add(b["reason"])
                counts["blocked"] += 1
                continue
            params = b["example"].copy()
            if "voice_id" in params:
                voices = b["fields"]["voice_id"]["voices"]
                counts["voices"] += len(voices)
                for v, info in voices.items():
                    for lang in ["", *info["languages"]]:
                        validate_inputs(b, {**params, "voice_id": v, "language": lang})
                params["voice_id"] = next(iter(voices))
            ids = validate_inputs(b, params)
            result = mapped(
                s, {"mode": label, "model_parameters": params}, assets, stores
            )
            assert result["mode"] == b["type"] and result["model"] == s["upstream_id"]
            for aid in ids:
                assert stores[aid] in canonical(result)
            if b.get("workflow", {}).get("parent"):
                counts["final"] += 1
            elif b["fixed"].get("draft"):
                counts["draft"] += 1
            else:
                counts["standard"] += 1
            if b["billing"] == "per_second":
                notes.add("按秒计费，报价与提交关闭")
            ok.append(label)
        if "1.0 Fast" in row["name"]:
            notes.add("此前估算不可用，本轮未复测")
        if row["id"] == "seedance-mini":
            notes.add("历史 x2v 文本、单图各成功一次")
        if row["id"] == "seedance-2.5":
            notes.add("草稿、定稿须分别确认")
        report.append(
            "|"
            + "|".join(
                [
                    row["name"],
                    row["id"],
                    s["upstream_id"],
                    ", ".join(s["branches"]),
                    ", ".join(
                        sorted(
                            {
                                str(b["version_id"])
                                for b in s["branches"].values()
                                if b["version_id"]
                            }
                        )
                    )
                    or "未提供",
                    row["version"],
                    str(len(ok)) + " PASS",
                    "，".join(sorted(notes)) or "未实测生成",
                ]
            )
            + "|"
        )
    print(media, len(items), dict(counts))
    report.append("")
Path("docs/MODEL_COVERAGE.md").write_text("\n".join(report))
