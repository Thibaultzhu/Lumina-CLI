"""Provider contracts and CLI transport. Never render child output in exceptions."""

import hashlib
import json
import os
import re
import selectors
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from . import policy
from .core import cache, canonical, home, mock, number, root, sign, uid


class Fault(Exception):
    def __init__(self, code, retry=False, ambiguous=False):
        self.code, self.retry, self.ambiguous = code, retry, ambiguous
        super().__init__(code)


@dataclass
class Result:
    state: str
    task_id: str = ""
    video: str = ""
    log_id: str = ""
    urls: tuple = ()
    media: str = "video"


class Provider(Protocol):
    capabilities: dict

    def health_check(self): ...
    def discover_models(self): ...
    def get_model_schema(self): ...
    def validate_request(self, p, schema): ...
    def prepare_resources(self, path): ...
    def estimate_usage(self, inputs): ...
    def submit_task(self, inputs): ...
    def query_task(self, task): ...
    def normalize_result(self, out): ...
    def normalize_error(self, out): ...


def identifier(value, store=False):
    if (
        not isinstance(value, str)
        or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,255}"
            if store
            else r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}",
            value,
        )
        or ".." in value
    ):
        raise Fault("INVALID_IDENTIFIER", ambiguous=True)
    return value


def normalize_error(obj):
    code = obj.get("code") if isinstance(obj, dict) else None
    if code in (
        "MCP_AUTH_INVALID",
        "MCP_AUTH_MISSING",
        "MCP_AUTH_EXPIRED",
        "MCP_INPUT_INVALID",
        "MCP_INPUT_LIMIT_BLOCKED",
        "MCP_RESOURCE_NOT_FOUND",
    ):
        return Fault(code)
    if code == "MCP_FEATURE_UNAVAILABLE":
        return Fault("FEATURE_UNAVAILABLE")
    if code == "MCP_API_NETWORK_ERROR":
        return Fault(code, obj.get("retryable") is True, True)
    return Fault("CLI_BUSINESS_ERROR" if code else "CLI_EXIT", False, True)


WRITE_COMMANDS = {("resource", "upload"), ("model", "run"), ("model", "estimate")}


def run_cli(args, timeout=35, fixture=False, directory=None):
    if (
        not fixture
        and tuple(args[:2]) in WRITE_COMMANDS
        and not policy.in_execution.get()
    ):
        raise Fault("LIVE_READ_ONLY")
    directory = directory or home
    cmd = (
        [sys.executable, str(root / "fixtures/mock_cli.py")]
        if fixture
        else [str(home / "bin/lumina")]
    )
    if not fixture and not (home / "bin/lumina").resolve().is_relative_to(
        home.resolve()
    ):
        raise Fault("CLI_PATH")
    try:
        p = subprocess.Popen(
            [*cmd, *args, "--output", "json"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=directory if not fixture else root,
            env={
                "HOME": str(directory),
                "PATH": "/usr/bin:/bin",
                "LANG": "en_US.UTF-8",
            },
            start_new_session=True,
        )
    except OSError:
        raise Fault("CLI_UNAVAILABLE") from None
    end = time.monotonic() + timeout
    buffers = [bytearray(), bytearray()]
    try:
        with selectors.DefaultSelector() as sel:
            for i, f in enumerate((p.stdout, p.stderr)):
                sel.register(f, selectors.EVENT_READ, i)
            while sel.get_map():
                left = end - time.monotonic()
                if left <= 0:
                    raise Fault("CLI_TIMEOUT", True, True)
                for key, _ in sel.select(left):
                    part = os.read(key.fd, 65536)
                    if not part:
                        sel.unregister(key.fd)
                    buffers[key.data].extend(part)
                    if len(buffers[key.data]) > 2**21:
                        raise Fault("CLI_OUTPUT_LIMIT", ambiguous=True)
        p.wait(timeout=max(0.01, end - time.monotonic()))
    except subprocess.TimeoutExpired:
        raise Fault("CLI_TIMEOUT", True, True) from None
    finally:
        if p.poll() is None or time.monotonic() >= end or sys.exc_info()[0] is not None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        p.wait()
        p.stdout.close()
        p.stderr.close()
    out, err = buffers
    if p.returncode:
        for line in reversed(err.splitlines()):
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            raise normalize_error(obj)
        raise Fault("CLI_EXIT", ambiguous=True)
    try:
        if len(out.splitlines()) != 1:
            raise ValueError
        obj = json.loads(out)
        if not isinstance(obj, dict):
            raise ValueError
    except ValueError:
        raise Fault("CLI_JSON", ambiguous=True) from None
    if obj.get("code", 0) != 0:
        raise normalize_error(obj)
    return obj


TEXT_MODE = "text-to-video"
IMAGE_MODE = "image-to-video"
TYPES = {TEXT_MODE: "x2v", IMAGE_MODE: "x2v"}
IDS = {TEXT_MODE: "6038371311067276384", IMAGE_MODE: "6038371311067276384"}
SCENARIOS = [
    "success",
    "queued",
    "failed",
    "policy",
    "submission_timeout",
    "query_timeout",
    "rate_limit",
    "invalid_credentials",
    "upload_failure",
    "download_failure",
    "download_once",
    "malformed",
    "exit",
]


class Common:
    normalize_error = staticmethod(normalize_error)

    def validate_request(self, p, schema):
        for k, values in schema["options"].items():
            if p.get(k) not in values:
                raise Fault("UNSUPPORTED_" + k.upper())
        if len(p["prompt"]) > schema["max_prompt"] or len(p["reference_assets"]) != int(
            p["mode"] == IMAGE_MODE
        ):
            raise Fault("INVALID_INPUT")
        if p.get("scenario", "success") not in schema["scenarios"]:
            raise Fault("INVALID_SCENARIO")
        if (
            p.get("duration") is not None
            and "duration" not in schema["options"]
            or p.get("frames") is not None
            and "frames" not in schema["options"]
        ):
            raise Fault("INVALID_DURATION")
        if p["model_parameters"]:
            raise Fault("UNSUPPORTED_PARAMETER")

    def normalize_result(self, out):
        if "draft_workflow" in out or "task_id" in out:
            raise Fault("UNSUPPORTED_WORKFLOW")
        log = identifier(out["log_id"]) if out.get("log_id") else ""
        for k in ("image", "audio"):
            urls = out.get(k + "s")
            if urls:
                if (
                    not isinstance(urls, list)
                    or len(urls) > 32
                    or not all(isinstance(u, str) and u for u in urls)
                ):
                    raise Fault("INVALID_OUTPUT")
                return Result("complete", urls=tuple(urls), media=k, log_id=log)
        if isinstance(out.get("video"), str) and out["video"]:
            return Result("complete", video=out["video"], log_id=log)
        d = out.get("data", {})
        if d.get("fail_reason") or str(d.get("status", "")).lower() in (
            "failed",
            "failure",
        ):
            return Result("failed", log_id=log)
        if not d.get("status"):
            raise Fault("UNKNOWN_RESPONSE", ambiguous=True)
        return Result(identifier(d["status"]), identifier(d["id"]), log_id=log)


class MockProvider(Common):
    capabilities = dict(mock=True, estimate=False, cancel=False, upload=True)

    def health_check(self):
        return (root / ".local/mock.mp4").exists()

    def discover_models(self):
        return ["mock-video", "mock-image", "mock-audio"]

    def get_model_schema(self):
        s = dict(
            options=dict(
                mode=[TEXT_MODE, IMAGE_MODE],
                resolution=["480p", "720p"],
                aspect_ratio=["16:9", "9:16", "1:1"],
                duration=[3, 5],
            ),
            max_prompt=1200,
            scenarios=SCENARIOS,
        )
        return "mock-video", "Motion Lab · Mock", s, s

    def prepare_resources(self, path):
        return "mock/" + hashlib.sha256(path.read_bytes()).hexdigest()

    def estimate_usage(self, inputs):
        return None

    def submit_task(self, inputs):
        s = inputs["scenario"]
        if inputs["mode"] == IMAGE_MODE:
            identifier(inputs.get("store_id"), True)
        if s in ["submission_timeout", "malformed", "exit"]:
            run_cli([s], 0.4, True)
        if s in ["rate_limit", "invalid_credentials", "policy"]:
            raise Fault(s.upper())
        return Result("queue", uid("mock_"))

    def query_task(self, task):
        s = task["request_payload"]["scenario"]
        if s == "query_timeout":
            raise Fault("QUERY_TIMEOUT", True)
        if s == "failed":
            return Result("failed")
        if task["polls"] < (3 if s == "queued" else 1):
            return Result("queue" if s == "queued" else "running")
        media = task.get("media", "video")
        if media != "video":
            return Result(
                "complete",
                urls=("mock://sample",)
                * task["request_payload"]["model_parameters"].get("count", 1),
                media=media,
            )
        return Result("complete", video="mock://sample")


class LuminaProvider(Common):
    def __init__(self, directory=home):
        self.directory = directory
        self.binding_wait = 0.0

    def authorize(self, key=None):
        if self.directory == home:
            raise Fault("SHARED_HOME")
        if key is None:
            result = run_cli(
                ("auth", "login-web"), timeout=240, directory=self.directory
            )
            if result.get("saved") is not True:
                raise Fault("AUTH_NOT_SAVED")
        else:
            run_cli(("auth", "set-api-key", key), directory=self.directory)

        # Share extra queue time across post-login reads. Never replay a CLI command.
        self.binding_wait = 180.0

    capabilities = dict(mock=False, estimate=True, cancel=False, upload=True)

    def call(self, *args):
        writing = args[:2] in WRITE_COMMANDS
        if writing and (mock or not policy.scope.get()):
            raise Fault("LIVE_READ_ONLY")
        token = uid()
        started = time.monotonic()
        deadline = started + 10 + self.binding_wait
        while True:
            for i in range(number("CLI_LIMIT", 1)):
                key = f"lumina:cli:{i}"
                if cache.set(key, token, nx=True, ex=42):
                    break
            else:
                if time.monotonic() >= deadline:
                    raise Fault("CLI_BUSY", True)
                time.sleep(0.12)
                continue
            break
        try:
            self.binding_wait = max(
                0.0, self.binding_wait - (time.monotonic() - started)
            )
            if writing:
                with policy.execution():
                    return run_cli(args, directory=self.directory)
            return run_cli(args, directory=self.directory)
        finally:
            try:
                cache.eval(
                    "if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('del',KEYS[1]) end",
                    1,
                    key,
                    token,
                )
            except Exception:
                pass

    def health_check(self):
        v = self.call("version")
        if (
            not v.get("managed")
            or v["cliVersion"] != "1.0.3"
            or v["skillVersion"] != "1.0.3"
        ):
            raise Fault("CLI_VERSION")
        me = self.call("me")
        user = self.call("user", "current")
        if user["data"] != me["user"] or user["code"] != 0:
            raise Fault("AUTH_MISMATCH")
        active = [a for a in self.call("auth", "list")["credentials"] if a["active"]]
        if len(active) != 1 or active[0]["user"] != user["data"]:
            raise Fault("AUTH_MISMATCH")
        return sign(active[0]["id"])

    def discover_models(self, media):
        return self.call("model", "list", "--" + media)["data"]

    def get_model_schema(self, media, mid):
        detail = self.call("model", "detail", mid, "--" + media)["data"]
        path = Path(self.call("model", "skill", mid, "--" + media)["path"]).resolve()
        if (
            not path.is_relative_to(
                self.directory.resolve() / ".byteartist-cli/model-skills"
            )
            or path.stat().st_size > 2000000
        ):
            raise Fault("SKILL_PATH")
        return detail, path.read_text()

    def prepare_resources(self, path):
        return identifier(
            self.call("resource", "upload", str(path))["store_ids"][0], True
        )

    def inputs(self, p, store=None):
        inputs = {k: p[k] for k in ["prompt", "resolution", "aspect_ratio", "frames"]}
        inputs.update(seed=-1, with_audio=True)
        if p["mode"] == IMAGE_MODE:
            inputs["mm"] = [
                dict(type="img", id=identifier(store, True), id_type="store_id")
            ]
        return dict(mode=p["mode"], inputs=inputs)

    def command(self, op, p):
        if "media" in p:
            k = p["media"]
            args = ["--type", identifier(p["mode"])] if k == "video" else ["--" + k]
            if op == "estimate" and k == "video":
                args.insert(0, "--video")
            if op == "run":
                args.append("--no-wait")
            return self.call(
                "model",
                op,
                identifier(p["model"]),
                *args,
                "--inputs",
                canonical(p["inputs"]),
            )
        m = p["mode"]
        return self.call(
            "model",
            op,
            IDS[m],
            "--type",
            TYPES[m],
            "--inputs",
            canonical(p["inputs"]),
            "--video" if op == "estimate" else "--no-wait",
        )

    def estimate_usage(self, inputs):
        result = self.command("estimate", inputs)
        estimate = Decimal(str(result["estimated_credits"]))
        balance = self.call("credits", "summary")["data"]["current_available"]
        if (
            result.get("per_second")
            or balance is None
            or not estimate.is_finite()
            or estimate < 0
            or Decimal(balance) < estimate
        ):
            raise Fault("QUOTA_UNCONFIRMED")
        return dict(estimate=str(estimate), available=balance)

    def submit_task(self, inputs):
        return self.normalize_result(self.command("run", inputs))

    @staticmethod
    def check_workflow(out, tid, mode, stage):
        if (
            out.get("task_id") != tid
            or out.get("model_id") != "seedance-2.5"
            or out.get("type") != mode
        ):
            raise Fault("TASK_MISMATCH")
        if out.get("fail_reason"):
            raise Fault("UPSTREAM_FAILED")
        wf = out.get("draft_workflow") or {}
        if wf.get("stage") != stage or wf.get("expired"):
            raise Fault("UNEXPECTED_WORKFLOW")
        if stage == "draft" and out.get("video"):
            if wf.get("expired") is not False or wf.get("can_finalize") is not True:
                raise Fault("DRAFT_UNAVAILABLE")
            return identifier(wf.get("draft_task_id"))

    def draft_id(self, tid, mode):
        out = self.call("model", "task", identifier(tid))
        result = self.check_workflow(out, tid, mode, "draft")
        if not result:
            raise Fault("DRAFT_UNAVAILABLE")
        return result

    def query_task(self, task):
        tid = identifier(task["provider_task_id"])
        out = self.call("model", "task", tid)
        if task.get("model_id") == "seedance-2.5":
            label = task["request_payload"]["mode"]
            stage = (
                label.rsplit("-", 1)[-1]
                if label.endswith(("-draft", "-final"))
                else None
            )
            if out.get("fail_reason") and out.get("task_id") == tid:
                return Result("failed")
            self.check_workflow(out, tid, label.split("-")[0], stage)
            if out.get("video"):
                out = {"video": out["video"]}
            else:
                out = {"data": {"id": tid, "status": out.get("status")}}
        r = self.normalize_result(out)
        if r.task_id and r.task_id != tid:
            raise Fault("TASK_MISMATCH")
        return r


provider = MockProvider() if mock else LuminaProvider()
