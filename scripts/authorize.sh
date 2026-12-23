#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export HOME="${CLI_HOME:-$PWD/.local/cli}"
cli="$HOME/bin/lumina"
if [ "${1:-}" = linux ]; then
  "$cli" auth login-web --copy-key --output json
  read -rsp 'Enter key locally: ' key
  echo
  "$cli" auth set-api-key "$key" --output json >/dev/null
  unset key
else
  "$cli" auth login-web --output json >/dev/null
fi
python3 - <<'PY'
import subprocess,json,os
def cmd(*args):
    return json.loads(subprocess.check_output([os.environ['HOME']+'/bin/lumina',*args,'--output','json']))
local=cmd('me')
remote=cmd('user','current')
assert remote['code']==0 and local['user']==remote['data']
print('Identity verified')
PY
