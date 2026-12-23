"""Print counts only. Never display a matched secret."""

import json
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values

configs = [*Path(".local/stacks").glob("*/.env")]
if Path(".env").is_file():
    configs.append(Path(".env"))
sensitive = []
for config in configs:
    values = dotenv_values(config)
    sensitive.extend(
        values[k].encode() for k in ["PG_PASSWORD", "REDIS_PASSWORD", "SECRET"]
    )
admins = list(Path(".local/stacks").glob("*/admin"))
sensitive.extend(p.read_bytes().strip() for p in admins)
sensitive.extend(p.read_bytes().strip() for p in Path(".local").glob("admin-*"))
for credential in Path(".local/cli/.byteartist-cli/credentials").rglob("*.json"):
    if credential.is_symlink():
        raise SystemExit("Unexpected symlink in private credentials")
    item = json.loads(credential.read_bytes())
    if isinstance(item, dict) and item.get("apiKey"):
        sensitive.append(item["apiKey"].encode())
names = (
    subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    .decode()
    .strip("\0")
    .split("\0")
)


def inspect(path, data, *, private_log=False):
    if not private_log and re.search(rb"(?:vid|img|aud)_[0-9a-f]{24}\b", data):
        raise SystemExit(f"Task identifier detected in {path}")
    if any(not secret or secret in data for secret in sensitive):
        raise SystemExit(f"Local secret detected in {path}")
    for pattern in (
        rb"lg_[A-Za-z0-9_-]{40,}",
        rb"(?<![A-Za-z0-9])[a-zA-Z]{2}[-_][a-zA-Z0-9]{32}(?![a-zA-Z0-9])",
        rb"(?i)[?&](?:sig|token|signature)=[A-Za-z0-9_%.-]{12,}",
        rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        rb'(?i)["\x27]?api_?key["\x27]?\s*[:=]\s*["\x27][A-Za-z0-9_-]{24,}',
    ):
        if re.search(pattern, data):
            raise SystemExit(f"Sensitive pattern detected in {path}")


def check_name(path):
    if (
        set(path.parts) & {".local", ".venv", ".byteartist-cli", "credentials"}
        or (path.name.startswith(".env") and path.name != ".env.example")
        or path.suffix.lower()
        in {".key", ".pem", ".sqlite", ".sqlite3", ".db", ".dump", ".p12", ".pfx"}
    ):
        raise SystemExit("Refusing a private path in Git")


# The staged blob can differ from the working copy.
for record in subprocess.check_output(["git", "ls-files", "--stage", "-z"]).split(
    b"\0"
):
    if not record:
        continue
    header, name = record.split(b"\t", 1)
    path = Path(name.decode())
    check_name(path)
    oid = header.split()[1].decode()
    inspect(path, subprocess.check_output(["git", "cat-file", "blob", oid]))

logs = [*Path(".local/mock").glob("*.log"), *Path(".local/lumina").glob("*.log")]
for path in [*map(Path, names), *logs]:
    if path not in logs:
        check_name(path)
    if path.is_symlink():
        raise SystemExit("Unexpected symlink")
    if not path.exists():
        continue
    data = path.read_bytes()
    inspect(path, data, private_log=path in logs)
    if path in logs:
        assert not any(
            x in data
            for x in [
                b"?sig=",
                b"&sig=",
                b"infer_mime=",
                b"Authorization: Bearer",
                b"A small red paper boat",
                b"A wave breaks against",
                b"A local gateway video test",
            ]
        ), path
for path in [
    *configs,
    *admins,
    *Path(".").glob(".local"),
    *Path(".local").glob("admin-*"),
    *Path(".local/cli/.byteartist-cli/credentials").rglob("*"),
]:
    assert not path.stat().st_mode & 0o077, path
print(
    len(names),
    "Git-visible files and",
    len(logs),
    "service logs checked; sensitive patterns absent",
)
