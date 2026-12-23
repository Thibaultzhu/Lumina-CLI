#!/usr/bin/env python3
import json
import sys
import time

case = sys.argv[1]
print("safe progress", file=sys.stderr)
if case == "submission_timeout":
    time.sleep(8)
if case == "exit":
    sys.exit(3)
if case == "malformed":
    print("{")
elif case == "big":
    print("X" * 2200000)
elif case == "auth":
    print('{"code":"MCP_AUTH_EXPIRED"}', file=sys.stderr)
    sys.exit(2)
elif case == "business":
    print('{"code":9}')
elif case == "video":
    print('{"video":"https://example.org/a.mp4?infer_mime=sniff"}')
else:
    print(
        json.dumps(dict(code=0, data=dict(id="fixture", status="queue"), log_id="test"))
    )
