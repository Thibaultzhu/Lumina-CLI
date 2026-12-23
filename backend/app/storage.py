import io
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from PIL import Image

from .core import data, env, mock, root, uid
from .providers import Fault

MAX = 100 * 1024 * 1024


class ObjectStore(Protocol):
    def path(self, tenant: str, key: str) -> Path: ...
    def delete(self, tenant: str, key: str) -> None: ...


class LocalStore:
    def path(self, tenant, key):
        if not re.fullmatch("[A-Za-z0-9_-]+", tenant) or not re.fullmatch(
            r"[a-f0-9]{24}\.(mp4|jpg|png|webp|wav|mp3|ogg)", key
        ):
            raise Fault("BAD_PATH")
        folder = data / tenant
        folder.mkdir(mode=0o700, exist_ok=True)
        p = folder / key
        if p.resolve() != p or not p.resolve().is_relative_to(data):
            raise Fault("BAD_PATH")
        return p

    def delete(self, tenant, key):
        self.path(tenant, key).unlink(missing_ok=True)


store = LocalStore()


def budget():
    if shutil.disk_usage(data).free < 2**30:
        raise Fault("DISK_SPACE")


def save_image(tenant, filename, mime, body):
    budget()
    if len(body) > 8 * 1024 * 1024:
        raise Fault("TOO_LARGE")
    if not re.fullmatch(r"[^/\\\x00]+\.(jpg|jpeg|png)", filename or "", re.I):
        raise Fault("BAD_FILENAME")
    ext = filename.lower().split(".")[-1].replace("jpeg", "jpg")
    try:
        with Image.open(io.BytesIO(body), formats=["JPEG", "PNG"]) as im:
            if (ext, mime, im.format) not in [
                ("jpg", "image/jpeg", "JPEG"),
                ("png", "image/png", "PNG"),
            ]:
                raise Fault("MIME_MISMATCH")
            w, h = im.size
            if im.is_animated or min(w, h) < 64 or max(w, h) > 4096 or w * h > 12000000:
                raise Fault("BAD_DIMENSIONS")
            im.load()
    except (ValueError, OSError, Image.DecompressionBombError):
        raise Fault("INVALID_IMAGE") from None
    key = uid() + "." + ext
    with store.path(tenant, key).open("xb") as f:
        f.write(body)
    return key, w, h


def resolve(url):
    u = urlsplit(url)
    host = u.hostname
    if (
        u.scheme != "https"
        or not host
        or u.netloc != host
        or u.fragment
        or not re.fullmatch("[a-z0-9.-]+", host)
        or host not in env.get("RESULT_HOSTS", "").split(",")
        or any(ord(ch) <= 32 for ch in url)
    ):
        raise Fault("RESULT_HOST_DENIED")
    ips = [a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
    if not ips or any(
        not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast
        for ip in ips
    ):
        raise Fault("UNSAFE_ADDRESS")
    return host, next((ip for ip in ips if ":" not in ip), f"[{ips[0]}]")


def download(url, path):
    host, ip = resolve(url)
    # curl reads the signed URL on stdin. No redirects, proxy, config, or second DNS lookup.
    if '"' in url or "\\" in url:
        raise Fault("UNSAFE_ADDRESS")
    r = subprocess.run(
        [
            "curl",
            "-q",
            "--config",
            "-",
            "--silent",
            "--fail",
            "--globoff",
            "--noproxy",
            "*",
            "--proto",
            "=https",
            "--max-time",
            "45",
            "--max-filesize",
            str(MAX),
            "--resolve",
            f"{host}:443:{ip}",
            "-o",
            str(path),
            "-w",
            "%{response_code} %{content_type}",
        ],
        input=('url = "' + url + '"\n').encode(),
        capture_output=True,
        timeout=50,
    )
    if r.returncode or not r.stdout.startswith(
        (
            b"200 video/mp4",
            b"200 application/octet-stream",
            b"200 image/",
            b"200 audio/",
        )
    ):
        raise Fault("DOWNLOAD_HTTP", True)


def verify(path):
    if not 512 < path.stat().st_size <= MAX:
        raise Fault("BAD_SIZE")
    with path.open("rb") as f:
        if f.read(12)[4:8] != b"ftyp":
            raise Fault("NOT_MP4")
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            "mov",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,codec_name,duration",
            "-of",
            "json",
            str(path),
        ],
        timeout=6,
        capture_output=True,
    )
    streams = json.loads(result.stdout).get("streams", [])
    if (
        result.returncode
        or not streams
        or not 0 < float(streams[0].get("duration", 0)) <= 120
        or not 0 < streams[0]["width"] * streams[0]["height"] <= 9000000
    ):
        raise Fault("INVALID_VIDEO")
    if subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-protocol_whitelist",
            "file",
            "-f",
            "mov",
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        timeout=10,
    ).returncode:
        raise Fault("DECODE_FAILED")


def audio_info(path):
    with path.open("rb") as f:
        head = f.read(12)
    fmt = (
        "wav"
        if head.startswith(b"RIFF") and head[8:] == b"WAVE"
        else "ogg"
        if head.startswith(b"OggS")
        else "mp3"
    )
    return fmt, probe(path, fmt, "a:0")[2]


def probe(path, fmt, stream):
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            fmt,
            "-select_streams",
            stream,
            "-show_entries",
            "stream=width,height,codec_name:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        timeout=8,
    )
    try:
        meta = json.loads(out.stdout)
        info = meta["streams"][0]
        duration = float(meta["format"]["duration"])
        if out.returncode or not 0 < duration <= 3600:
            raise ValueError()
        if fmt == "ogg" and info["codec_name"] not in ("opus", "vorbis"):
            raise ValueError()
        return info.get("width", 0), info.get("height", 0), duration
    except (IndexError, KeyError, ValueError):
        raise Fault("INVALID_MEDIA") from None


def save_media(tenant, filename, mime, body):
    allowed = {
        "audio/mpeg": "mp3",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "video/mp4": "mp4",
    }
    if mime not in allowed:
        return (*save_image(tenant, filename, mime, body), None)
    budget()
    ext = allowed[mime]
    if len(body) > 8388608 or not re.fullmatch(
        r"[^/\\\x00]+\." + ext, filename or "", re.I
    ):
        raise Fault("INVALID_MEDIA")
    key = uid() + "." + ext
    path = store.path(tenant, key)
    try:
        path.write_bytes(body)
        if ext == "mp4":
            verify(path)
            return key, *probe(path, "mov", "v:0")
        fmt, duration = audio_info(path)
        if fmt != ext:
            raise Fault("MIME_MISMATCH")
        return key, 0, 0, duration
    except Exception:
        path.unlink(missing_ok=True)
        raise


def deliver(task, url):
    budget()
    media = task.get("media", "video")
    with tempfile.TemporaryDirectory(dir=data) as tmp:
        path = Path(tmp) / "out.mp4"
        if mock:
            s = task["request_payload"]["scenario"]
            if (
                s == "download_failure"
                or s == "download_once"
                and task["retry_count"] == 0
            ):
                raise Fault("DOWNLOAD_HTTP", True)
            if media == "image":
                Image.new("RGB", (512, 320), (24, 103, 153)).save(path, "PNG")
            elif media == "audio":
                import math
                import struct
                import wave

                with wave.open(str(path), "wb") as f:
                    f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                    f.writeframes(
                        b"".join(
                            struct.pack(
                                "<h", int(1500 * math.sin(i * math.pi * 440 / 8000))
                            )
                            for i in range(16000)
                        )
                    )
            else:
                shutil.copyfile(root / ".local/mock.mp4", path)
        else:
            download(url, path)
        if not 0 < path.stat().st_size <= MAX:
            raise Fault("BAD_SIZE")
        if media == "image":
            with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as im:
                if im.width * im.height > 36000000 or im.is_animated:
                    raise Fault("INVALID_IMAGE")
                im.load()
                ext = im.format.lower().replace("jpeg", "jpg")
        elif media == "audio":
            ext, _ = audio_info(path)
        else:
            verify(path)
            ext = "mp4"
        key = uid() + "." + ext
        os.replace(path, store.path(task["tenant_id"], key))
    return key
