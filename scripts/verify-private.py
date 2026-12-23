"""Print counts only. Never display a matched secret."""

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
names = (
    subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    .decode()
    .strip("\0")
    .split("\0")
)
assert not any(
    n.startswith((".local/", ".env/", ".venv/")) or n == ".env" for n in names
)
logs = [*Path(".local/mock").glob("*.log"), *Path(".local/lumina").glob("*.log")]
for path in [*map(Path, names), *logs]:
    data = path.read_bytes()
    assert all(s and s not in data for s in sensitive), path
    assert not re.search(rb"lg_[A-Za-z0-9_-]{40,}", data), path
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
