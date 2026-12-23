#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
uname -ms
if command -v sw_vers >/dev/null; then sw_vers; fi
df -h .
test -w .
git --version
python3 --version
uv --version
node --version
npm --version
docker --version
docker compose version
docker info --format 'Server {{.ServerVersion}}'
ffmpeg -version | head -1
ffprobe -version | head -1
if [ -x .local/cli/bin/lumina ]; then HOME="$PWD/.local/cli" .local/cli/bin/lumina version --output json;else echo 'Optional live CLI not installed';fi
for port in 3000 8000 15432 16379 13001 18001 25432 26379; do lsof -nP -iTCP:$port -sTCP:LISTEN || true; done
for url in https://pypi.org/simple/fastapi/ https://registry.npmjs.org/react https://ai.byteplus.com/lumina/en/cli https://lumina-cli.tos-ap-southeast-1.bytepluses.com/lumina/VERSION; do
 curl -fsSL --max-time 15 -o /dev/null -w '%{http_code} %{url_effective}\n' "$url"
done
