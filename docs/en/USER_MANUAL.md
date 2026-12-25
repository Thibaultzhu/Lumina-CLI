# Using Lumina API Gateway

[简体中文](../USER_MANUAL.md) · **English** · [Home](../../README.en.md) · [Installation](DEPLOYMENT.md) · [Deployment prompts](DEPLOYMENT_PROMPT.md)

Ask the operator for the Web URL, API base, environment and registration policy. Without a service, start a private Mock installation first.

## Interface language

Choose **Auto**, **简体中文** or **English** on the sign-in screen or in the console header. Auto follows the first supported browser language and falls back to English. This preference is saved for this site in the current browser and shared across same-origin tabs. Clear site data to reset it. The first upgrade defaults to Auto, so reselect any previous override. Switching keeps your session, form inputs, model IDs, parameter names and API payloads intact.

## Costs and permissions

| Action | Mock | Live |
|---|---|---|
| Login, documentation, Gateway Key creation | Local only | No generation |
| Connect and synchronize | Simulated identity | Authorized official account and metadata queries |
| Validate locally | Checks parameters | No upload, estimate, queue or generation |
| Upload and estimate | Test media only, no credit quote | May store or stage files upstream. Obtain permission first |
| Generate | Simulated task with internal usage | May spend real credits. Approve each request separately |
| Query and download an existing result | Local fixtures | No new generation. Access and retention still apply |

For a validation-only exercise avoid uploads, estimates and Generate. A model in the catalog does not prove upstream generation rights.

## Customers

### Sign up and connect

1. Sign in with your gateway account or choose **Create personal account**. Use 3–48 characters for the username. Start with an English letter or digit. Subsequent characters may include dots, underscores or hyphens. Choose a unique 12–128 character password. If registration is disabled contact the administrator.
2. Open **Lumina account**. In Mock choose **Connect mock account**. Never enter real credentials in Mock.
3. In Live, an eligible local Mac can use **Connect to Lumina** and authorize in the official browser. For remote installations select **Get Lumina API Key**, sign in to [official key management](https://ai.byteplus.com/lumina/en/keys), create or copy a key, then return to your trusted gateway. Paste it into the protected field and select **Verify and connect**. The gateway cannot silently issue official keys.
4. Wait for the synced status. Verify the identity, balance and model count. A dash means unavailable. Use **Refresh credits and models** if needed. Check official access before repeating a failed connection.
5. Resolve pending jobs before changing accounts. Disconnecting revokes this workspace's Gateway keys. Revoke upstream keys separately. After a replacement, sync again and issue new application credentials.

### Playground and downloads

Choose **Mock image**, t2i, enter a prompt, set count to 1–3 and click **Validate locally**. Stop when validation reports that nothing was submitted. Mock audio uses t2a and text. Mock video supports text or an authorized reference image, resolution, aspect ratio and duration.

For a complete Mock trial check the environment indicator before choosing Generate. Mock produces MP4, PNG or WAV fixtures. For Live choose the current model version and mode. Respect required fields, voice/language compatibility and reference order. Stage media only with permission. Some per-second modes support validation only. For approved work, choose **Estimate & review**, check the account, inputs, scope, cost and available credits, then approve once or cancel. Parameter changes, expiration, drafts and final renders require separate review.

Open **Tasks** or **History** for status and events. Download each result before retention expires. A link lasts about five minutes. Refresh the task for a new one. Anyone holding a valid signed link can use it. Do not forward it. If submission is uncertain, record the request ID, task ID and time for private administrator review. Never click Generate again to recover a download. Usage shows requests and task outcomes. Check official billing for actual charges.

## Application developers

Open **API Keys → Create key**. Supply a name, RPM (1–1200), validity (1–365 days) and only required models. Choose **Issue key**. Keep the one-time `lg_` secret in server-side secret storage. The `key_` identifier selects an approval target and cannot authenticate a request. Rotate a lost key and revoke the old one. Never embed keys in browser scripts, Git, screenshots, URLs or chat.

### Validation-only HTTP exercise

Use a fresh local HTTP Mock installation (option 1) and a temporary Gateway Key permitting **only mock-image**. Confirm that mock-audio is enabled in the workspace. Save the following as `validate_demo.py` and run `python3 validate_demo.py` in a trusted interactive terminal. Enter the API base including the port, without /v1. Stop if input cannot be hidden. This script does not follow redirects, upload assets or create a job. For option 5 use the [TLS rehearsal procedure](DEPLOYMENT.md).

```python
import getpass
import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit

base = input("Mock API Base URL > ").strip().rstrip("/")
u = urlsplit(base)
if u.scheme != "http" or u.hostname != "127.0.0.1" or not u.port or u.netloc != f"127.0.0.1:{u.port}" or u.path or u.query or u.fragment:
    raise SystemExit("Use the local Mock loopback URL with a port")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
with client.open(base + "/health", timeout=10) as response:
    if json.load(response)["mode"] != "mock":
        raise SystemExit("Mock only")
key = getpass.getpass("Gateway Key > ")
if not key.startswith("lg_"):
    raise SystemExit("Use a Gateway Key")

def request(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    req = urllib.request.Request(base + path, data=data, headers=headers)
    with client.open(req, timeout=10) as response:
        return json.load(response)

models = request("/v1/models")
model = next((m for m in models if m["id"] == "mock-image"), None)
if not model:
    raise SystemExit("This key cannot access mock-image")
body = {"model": model["id"], "mode": "t2i", "schema_version": model["version"],
        "model_parameters": {"prompt": "Clouds over hills", "count": 1}}
result = request("/v1/generations/validate", body)
print("valid", result["valid"], "submitted", result["submitted"])
try:
    request("/v1/models/mock-audio")
except urllib.error.HTTPError as error:
    print("mock-audio HTTP", error.code)
else:
    print("This key can also read mock-audio. Check the allowlist.")
```

Expect `valid True submitted False` and HTTP 403 or 404 for audio. This verifies gateway scope only. Revoke your temporary key afterward. Continue with the [API guide](API_CONTRACT.md) for requests, polling and error handling.

## Administrators

1. Use the instance-specific admin file. Confirm the environment, registration policy, workspace and write gate. Customers need separate accounts.
2. Under **Settings**, select an approved API Base URL and a 60–604800 second sync interval. Check the last and next refresh. A failed refresh keeps the previous snapshot and normally retries after five minutes.
3. Under **Write access**, review the gate, user and generation status, API and Playground switches, allowed models, key status, daily and monthly quotas and concurrency. An empty model list denies all. A blank budget is unlimited and zero allows no allocation. Usage is reserved at enqueue time by UTC day/month. Mock reserves one unit. The lowest applicable concurrency limit wins.
4. After closing the gate, wait for the committed change. Pending approvals and unsent work cannot be reused. Already accepted tasks continue polling and downloading. Review audit logs and reconcile unknown submissions using verified upstream evidence. Restarts preserve policy.

## Troubleshooting

For 401 check credentials and expiry. For 403 or 404 check the workspace and model scope. For 409 refresh versions and check idempotency. For 413 or 422 inspect media and fields, including MODEL_UNAVAILABLE for a denied model. For 429 check rate, queue and budgets. Login loops can indicate proxy, HTTPS or third-party cookie issues. For broken downloads refresh the task and check retention and the external API base.
