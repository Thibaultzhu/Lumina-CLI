#!/bin/sh
set -eu
url=${UI_API_URL:-}
if [ -n "$url" ]; then
  case "$url" in *[!a-zA-Z0-9.:/_~-]*) exit 1;; esac
  case "$url" in https://*|http://*) ;; *) exit 1;; esac
fi
printf 'window.LUMINA_API="%s";\n' "$url" > /tmp/runtime.js
