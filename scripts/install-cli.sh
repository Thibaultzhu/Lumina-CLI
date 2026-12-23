#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export HOME="${CLI_HOME:-$PWD/.local/cli}"
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"
if [ ! -x "$HOME/bin/lumina" ]; then
  [ ! -e "$HOME/skill" ] && [ ! -e "$HOME/bin/lumina" ] || { echo 'Existing skill or launcher detected. Stop to preserve it.';exit 1; }
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  base=https://lumina-cli.tos-ap-southeast-1.bytepluses.com/lumina
  version=$(curl --max-time 30 -fsS "$base/VERSION" | tr -d '\r\n')
  [ "$version" = '1.0.3' ] || { echo 'Release changed. Review the CLI contract before installing.';exit 1; }
  curl --max-time 60 -fsS "$base/skill.zip" -o "$tmp/skill.zip"
  curl --max-time 30 -fsS "$base/$version/SHA256SUMS" -o "$tmp/sums"
  digest=224e27639673f8f319278d43f89cfdb9b1d8c8681c895c09e71696ccd9e01942
  grep -Eq "^$digest +skill.zip$" "$tmp/sums"
  (cd "$tmp"; echo "$digest  skill.zip" | shasum -a 256 -c -; unzip -q skill.zip)
  mkdir -p "$HOME"
  bash "$tmp/scripts/install.sh" --install-dir "$HOME/bin" --skill-dir "$HOME/skill" --skip-path
fi
"$HOME/bin/lumina" install --output json
"$HOME/bin/lumina" version --output json | python3 -c 'import sys,json;v=json.load(sys.stdin);assert v["cliVersion"]==v["skillVersion"]=="1.0.3" and v["managed"];print("Lumina 1.0.3 managed")'
