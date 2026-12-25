# HTTP operations and business rules

[简体中文](../ROUTES.md) · **English** · [Home](../../README.en.md) · [Architecture](ARCHITECTURE.md) · [Examples](API_CONTRACT.md) · [Source](../../backend/app/api.py)

All 51 explicit FastAPI operations are relative to the API Base URL. Replace parameters in braces. Check the deployed OpenAPI document and current model definition for fields. SPA routes and automatic CORS preflight are excluded.

**Public** requires no login. Registration remains rate limited. **Caller** accepts a session or Gateway Bearer token. Authorization takes precedence and a failed token cannot fall back to cookies. **Session** requires a login cookie. **Owner** requires an owner or administrator session. **Admin** requires the admin role. **Platform** also requires the local workspace. **Signed** requires a valid download signature.

Use X-CSRF for session writes. Reserve official Lumina keys for account binding. The gateway checks host, origin and body constraints, then identity, tenant, key and rate limits on protected routes. Keep X-Request-ID for troubleshooting.


## Health and documentation

| Method | Path | Access | Behavior |
|---|---|---|---|
| GET | `/health` | Public | Process status, provider mode and registration switch. |
| GET | `/ready` | Public | Check the database, Redis and four worker heartbeats. Returns 503 if unavailable. |
| GET | `/openapi.json` | Public | Global OpenAPI document with the trusted external address. |
| GET | `/docs` | Public | Direct API traffic opens Swagger. The web server serves console docs here. |
| GET | `/swagger` | Public | Load Swagger with the public OpenAPI address. |
| GET | `/metrics` | Admin | Audited Prometheus metrics. |
| GET | `/admin/provider` | Admin | Cached provider health, version, capabilities, disk and process limits. |

## Accounts and workspaces

| Method | Path | Access | Behavior |
|---|---|---|---|
| POST | `/admin/register` | Public | Create a tenant, user and session when registration is enabled. Returns 201 or 409 for duplicate names. |
| POST | `/admin/login` | Public | Verify credentials, set an HttpOnly cookie and return a CSRF token. |
| GET | `/admin/me` | Session | Read role, workspace, canonical API address and channel write access. |
| POST | `/admin/logout` | Caller | Clear the session and cookie. Revoke keys separately. |
| GET | `/admin/connection` | Owner | Read connection method, status, model count, balance and refresh time. |
| POST | `/admin/connection` | Owner | Start web, key, mock or refresh flow. Poll connection status after 202. |
| DELETE | `/admin/connection` | Owner | Check sync and pending tasks before disconnecting and revoking workspace keys. |

## Models, sync and deployment

| Method | Path | Access | Behavior |
|---|---|---|---|
| GET | `/v1/models` | Caller | List enabled models, versions and definitions visible to this caller. |
| GET | `/v1/models/{model_id}` | Caller | Read one model. Hidden models return 404. |
| GET | `/v1/models/{model_id}/openapi.json` | Caller | Build constraints and examples for dynamic branches. Returns 422 if unavailable. |
| GET | `/admin/models` | Admin | Include disabled models in the current scope. |
| GET | `/admin/models/{model_id}/versions` | Admin | Read accessible historical parameter snapshots. |
| PATCH | `/admin/models/{model_id}` | Platform | Set the enabled query parameter and audit the change. |
| GET | `/admin/sync` | Owner | Read status, last attempt, last success and next scheduled sync. |
| POST | `/admin/sync` | Owner | Request a workspace or platform refresh. Poll status for the outcome. |
| GET | `/admin/deployment` | Platform | Read trusted addresses, current base, sync interval and revision. |
| PATCH | `/admin/deployment` | Platform | Supply api_url, sync_seconds and version. Unregistered addresses are rejected and stale revisions return 409. |

## Keys and administration

| Method | Path | Access | Behavior |
|---|---|---|---|
| POST | `/admin/keys` | Owner | Check generation and API rights, model scope, rate and expiry. Returns the full key once with 201. |
| GET | `/admin/keys` | Owner | Read IDs, prefixes, scope, counters, expiry and status. |
| DELETE | `/admin/keys/{kid}` | Owner | Permanently revoke a workspace key and audit the change. |
| GET | `/admin/control` | Platform | Read write policy, user grants, usage, model access, keys and concurrency. |
| PATCH | `/admin/control/gate` | Platform | Set enabled with epoch. Disabling stops unsent queued and preparing tasks. |
| PATCH | `/admin/control/users/{user}` | Platform | Use policy_version to update user access, channels, models, daily and monthly budgets and concurrency. |
| PATCH | `/admin/control/users/{user}/keys/{kid}` | Platform | Check ownership and revision before changing status, models, RPM or expiry. |
| PATCH | `/admin/settings` | Admin | Change tenant retention, rpm and active_limit. Live currently requires active_limit of 1. |
| GET | `/admin/logs` | Admin | Search audit records with q. |

## Assets, validation and estimates

| Method | Path | Access | Behavior |
|---|---|---|---|
| POST | `/v1/assets` | Caller | Write permission required. Validate the multipart file field and store privately. Returns 201 with asset ID. |
| GET | `/v1/assets/{asset_id}` | Caller | Return type, size and dimensions of an unexpired tenant asset or 404. |
| POST | `/v1/generations/validate` | Caller | Check mode, version, parameters and assets locally. Returns valid, version, endpoint, assets and submitted=false. |
| POST | `/admin/estimate` | Owner | Live estimate may stage files. Specify X-Gateway-Key-Id for API use. Issues a single-use quote without creating a task. |

## Tasks, downloads and usage

| Method | Path | Access | Behavior |
|---|---|---|---|
| POST | `/v1/videos/generations` | Caller | Create a video after checking mode, assets and approval. |
| POST | `/v1/images/generations` | Caller | Create an image task. Some models return multiple outputs. |
| POST | `/v1/audio/generations` | Caller | Create audio after branch-specific checks for text, voice and language. |
| GET | `/v1/generations` | Caller | List all three media types, newest first. |
| GET | `/v1/generations/{tid}` | Caller | Read media type, status, events and results. |
| GET | `/v1/videos/generations` | Caller | List videos by page. |
| GET | `/v1/videos/generations/{tid}` | Caller | Read one video task. |
| GET | `/v1/images/generations` | Caller | List images by page. |
| GET | `/v1/images/generations/{tid}` | Caller | Read one image task with result links. |
| GET | `/v1/audio/generations` | Caller | List audio by page. |
| GET | `/v1/audio/generations/{tid}` | Caller | Read one audio task. |
| GET | `/files/{tid}` | Signed | Check expires, sig and index. Use download for attachment mode. Invalid or expired links return 403 and removed files return 410. |
| GET | `/v1/usage` | Caller | Set days from 1 to 365, default 7. Read totals, trends and key groups. Requests count cumulative authenticated traffic. |
| POST | `/admin/tasks/{tid}/review` | Admin | Within this tenant only, use retry_download, resume_poll, attach or close. Invalid transitions return 409. |

## Error handling

| HTTP | Next step |
|---|---|
| 401 | Sign in again or replace an invalid or revoked key. |
| 403 | Check error.code, origin, authorization, approval and signature. |
| 404 | Check tenant and visibility in the list before retrying. |
| 409 | Read the latest version and original task before changing or replaying a request. |
| 413 / 422 | Check size and dynamic schema. MODEL_UNAVAILABLE can also indicate model restrictions. |
| 429 | Distinguish a temporary rate or queue limit from exhausted budgets. Avoid repeated submissions. |
| 503 | Inspect readiness and container health. |

For a [no-generation exercise](USER_MANUAL.md), list models, fetch a model contract and validate with the same key. Verify submitted=false.
