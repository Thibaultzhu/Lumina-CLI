# Gateway API v1

[简体中文](../API_CONTRACT.md) · **English** · [Home](../../README.en.md) · [All HTTP routes](ROUTES.md) · [Architecture](ARCHITECTURE.md)

Use the API base printed at installation, including any proxy prefix exactly once. Append /swagger or /openapi.json to inspect the runtime contract. Web /docs opens the console documentation. The API base itself does not include /v1. Never derive published addresses from arbitrary request headers.

## Authentication and policy

Applications send `Authorization: Bearer <Gateway Key>`. An Authorization header takes precedence over browser cookies. Owner and administrator operations require a login session. Include X-CSRF on session writes. Never send an official Lumina credential as a Gateway Key. Signed files have separate authorization.

Register with username and password where allowed. POST /admin/connection with method web on a supported local Mac, key with api_key on a trusted instance, mock in Mock, or refresh. A 202 starts asynchronous work. Poll GET /admin/connection. DELETE disconnects and revokes workspace application keys.

Administrators read GET /admin/deployment before updating api_url, sync_seconds and version with PATCH. Untrusted addresses are rejected. A stale version returns 409. Keep the old endpoint available for outstanding five-minute links. GET /admin/sync shows per-scope status, last attempt, success, next run and failure. POST requests refresh. Model enablement and existing key scopes survive synchronization.

## Discover and validate

1. GET /v1/models returns permitted IDs, versions and schemas. Choose a mode from schema.branches and use schema.endpoint for the media route. Read required fields, fixed values, constraints, examples and billing.
2. GET /v1/models/{model_id}/openapi.json describes dynamic request examples. Use model, mode, schema_version and model_parameters. The gateway injects fixed fields. Legacy mock-video uses top-level fields instead.
3. POST /v1/generations/validate checks the request locally. A successful response includes valid=true, submitted=false, version, endpoint and the asset count. A stale schema returns 409. Refresh and review changed inputs.
4. See the [validation-only example](USER_MANUAL.md) or inspect **API Documentation** for curl, Python and Node.js. With the project Python environment, set LUMINA_API_BASE and LUMINA_KEY privately and use the commands below only for models available to your key. Inspect output in a private terminal.

```bash
.venv/bin/python examples/catalog.py
.venv/bin/python examples/catalog.py seedance-mini x2v --validate
.venv/bin/python examples/catalog.py 7706155211795485567 t2i --validate
.venv/bin/python examples/catalog.py 5539853631544672200 t2a
```

For voice models choose a listed voice. Explicit languages must match it. Supply --params with a file containing model_parameters when needed. Replace placeholders with owned asset IDs in the required order. Never send raw upstream Store IDs. Per-second modes without a confirmed total are validation-only. Draft and final stages require independent approvals. Use draft_parent with an eligible successful local draft.

## Create and retrieve results

- With upload permission, POST /v1/assets as multipart field file. Use the returned ID in the same tenant. GET /v1/assets/{asset_id} reads unexpired metadata.
- In Live, the owner uses a session and X-CSRF to POST /admin/estimate. This may stage media. To approve an application request include X-Gateway-Key-Id with the intended key identifier. Omit it for the session channel. Review cost, account and inputs. Never auto-confirm.
- Only after explicit approval submit the identical body with the appropriate credentials, X-Approval and a unique Idempotency-Key. Quotes are single-use and expire in ten minutes. The worker checks policy, identity and estimate again.
- POST /v1/videos/generations, /v1/images/generations or /v1/audio/generations returns 202. Keep the internal ID. Poll GET /v1/generations/{tid} or the matching media endpoint. List tasks with page, limit, status and q.
- A replay with matching tenant, actor, key, media and normalized input returns the original job. Reusing the key with conflicting input returns 409. On timeout check history before retrying. Never resubmit an uncertain generation.
- On success output.urls lists signed downloads. output.url is the first result. Range is supported. Add &download=true to request an attachment. A link expires after about five minutes. Re-read the task for another link while files remain available.
- GET /v1/usage?days=7 returns counts, timing and series. requests is cumulative. Reservations and observed charges are distinct.

## Mock-only examples

Each example below creates one simulated video. Use an authorized local Mock service with mock-video enabled. For a validation-only test use the user manual instead. Set BASE to the actual HTTP loopback base and load the temporary Gateway key without putting it in history. This setup uses zsh.

```zsh
read -rs 'LUMINA_KEY?Gateway key: '; echo; export LUMINA_KEY
export BASE=http://127.0.0.1:8000
```

### curl

Run in a private terminal with curl supporting --json and jq. Confirm the target before supplying a key.

```bash
test "$(curl -qfsS --noproxy '*' "$BASE/health" | jq -r .mode)" = mock &&
curl -qfsS --noproxy '*' -H "Authorization: Bearer $LUMINA_KEY" \
  -H "Idempotency-Key: $(uuidgen)" \
  --json '{"model":"mock-video","mode":"text-to-video","prompt":"A calm lake","duration":3,"resolution":"480p","aspect_ratio":"16:9"}' \
  "$BASE/v1/videos/generations" | jq '{id,status}'
```

### Python 3.12 with httpx

```python
import os, time, uuid, httpx
base = os.environ["BASE"].rstrip("/")
with httpx.Client(base_url=base, trust_env=False) as client:
    if client.get("/health").raise_for_status().json()["mode"] != "mock":
        raise SystemExit("Mock only")
    client.headers["Authorization"] = "Bearer " + os.environ["LUMINA_KEY"]
    body = dict(model="mock-video", mode="text-to-video", prompt="A calm lake",
                duration=3, resolution="480p", aspect_ratio="16:9")
    job = client.post("/v1/videos/generations", json=body,
                      headers={"Idempotency-Key": str(uuid.uuid4())}).raise_for_status().json()
    for _ in range(30):
        task = client.get("/v1/generations/" + job["id"]).raise_for_status().json()
        print(task["status"])
        if task["status"] in {"succeeded","failed","review","submission_unknown","download_failed"}:
            break
        time.sleep(2)
```

### Node.js 22 ES module

```js
const base = process.env.BASE
if ((await (await fetch(base + "/health", {redirect:"error"})).json()).mode !== "mock")
  throw Error("Mock only")
const headers = {Authorization: "Bearer " + process.env.LUMINA_KEY}
const response = await fetch(base + "/v1/videos/generations", {
  method:"POST", redirect:"error",
  headers:{...headers,"Content-Type":"application/json","Idempotency-Key":crypto.randomUUID()},
  body:JSON.stringify({model:"mock-video", mode:"text-to-video", prompt:"A calm lake",
                      duration:3, resolution:"480p", aspect_ratio:"16:9"})
})
if (!response.ok) throw Error(String(response.status))
const {id} = await response.json()
const result = await fetch(base + "/v1/generations/" + id, {headers, redirect:"error"})
if (!result.ok) throw Error(String(result.status))
console.log((await result.json()).status)
```

Revoke the temporary key and run `unset LUMINA_KEY` after the exercise. Responses carry X-Request-ID. Use error.code, message and retryable to decide the next step. See the [route index](ROUTES.md) for error handling and [task recovery](ARCHITECTURE.md#delivery) for manual reconciliation.
