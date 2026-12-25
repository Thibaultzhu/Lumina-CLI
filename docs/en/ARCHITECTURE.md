# Lumina API Gateway architecture and business flows

[简体中文](../ARCHITECTURE.md) · **English** · [System overview](../../README.en.md#architecture) · [HTTP routes](ROUTES.md) · [API guide](API_CONTRACT.md) · [Deployment](DEPLOYMENT.md)

One deployment uses either Mock or Lumina. Each customer connects a Lumina account in a workspace. Applications use Gateway keys. FastAPI resolves the workspace, model snapshot and effective policy before workers use workspace credentials.

## Components and trust boundaries

| Component | Responsibilities |
|---|---|
| [React console](../../frontend/src/main.tsx) | Login, account connections, [dynamic forms](../../frontend/src/SchemaExplorer.tsx), history, usage and [administration](../../frontend/src/Control.tsx) |
| [Nginx](../../deploy/nginx.conf) and [runtime configuration](../../deploy/runtime.sh) | Static files, same-origin API routing and browser API address |
| [FastAPI](../../backend/app/api.py) and [policy](../../backend/app/policy.py) | Authentication, authorization, validation, quotes, admission, task lookup and signed delivery |
| [Connections](../../backend/app/connections.py), [registry](../../backend/app/registry.py) and [catalog](../../backend/app/catalog.py) | Credential isolation, discovery, versions and normalized model parameters |
| [Workers](../../backend/app/jobs.py) and [providers](../../backend/app/providers.py) | Event delivery, claims, input mapping, CLI or mock execution, polling and recovery |
| [Storage](../../backend/app/storage.py), [core](../../backend/app/core.py) and [deployment](../../backend/app/deployment.py) | File checks, database access, signing, external addresses and sync clocks |

On a development Mac, Vite proxies browser traffic to the host API. Workers also run on the host. [Compose](../../docker-compose.yml) starts eight core services on one machine, including web, API, four workers, PostgreSQL and Redis. Managed Caddy adds an edge service. Operators manage existing proxies. The web route `/docs` serves console documentation. Direct API routes `/docs` and `/swagger` serve Swagger.

Browsers use `UI_API_URL` or the current origin. Administrators select a canonical API Base URL from trusted deployment addresses for OpenAPI, examples and signed links. Changes do not forward browser credentials to a new domain. Strip an API prefix exactly once at the proxy. Arbitrary request headers cannot define the canonical address.

### Data isolation

- **PostgreSQL** owns task state, tenant and user records, key digests, encrypted connections, model versions, events, accounting, audit, write policy and deployment settings. Back up the matching instance secret alongside [database migrations](../../backend/alembic/versions) and data in separately protected storage.
- **Redis** holds sessions, counters, encrypted quotes, slots, heartbeats and queued IDs with versions. Pending database events can restore work. Lost sessions and quotes require login and approval again.
- **Private volumes** hold tenant assets and outputs until cleanup. File retention is independent of link expiration.
- **CLI** uses instance metadata and a temporary HOME for personal calls. Credentials are decrypted per workspace. Normal exit removes that directory. Restrict host and backup access.

Registration creates a tenant and owner. Platform administrators manage global policy, but normal task queries and review remain tenant scoped. Within a workspace, a key can read history for permitted models even when another key created the task. Use separate workspaces for customers requiring isolation.

<a id="sync"></a>
## Account binding and model sync

```mermaid
flowchart TD
    A["Owner connects an account"] --> B["Verify identity and balance"]
    B --> C["Discover models, modes and versions"]
    D["Manual refresh or scheduled sync"] --> C
    C --> E["Read details, skills and voice metadata"]
    E --> F["Normalize fields and save versioned snapshots"]
    F --> G["Filter by workspace and policy"]
    G --> H["Playground forms"]
    G --> I["OpenAPI and examples"]
    G --> J["Server validation"]
```

1. A Mac supporting local callbacks can use browser authorization. Remote Live users bind an official key over HTTPS. Mock supports simulated connection and refresh. Poll connection status after HTTP 202.
2. Each mode defines required and fixed fields, asset types and billing. Catalog visibility does not prove that generation will succeed.
3. Dispatch checks roughly every five seconds. The default interval is six hours, configurable from 60 to 604800 seconds. Failures retry after about five minutes, subject to load. Platform and workspace clocks are separate.
4. On a stale version conflict, reload the definition and ask the user to review changes. Resolve unfinished tasks before replacing or removing a connection. Disconnecting revokes workspace Gateway keys. Revoke official keys separately at Lumina.

<a id="validate"></a>
## Validation and approval

```mermaid
flowchart TD
    A["Authenticate and resolve tenant"] --> B["Check model scope, schema, version and assets"]
    B --> C["Validate only · submitted=false"]
    B --> D["Check write gate, user, channel and key"]
    D --> E{"Provider"}
    E -->|Live| F["Owner estimates cost and reviews quote"]
    F --> G["Match approval to request and account"]
    G --> H["Check idempotency, queue and budget"]
    E -->|Mock| H
    H --> I["Create task and reserve usage"]
```

Bearer authentication takes precedence over a session. Session writes require `X-CSRF`. Disabled users and tenants lose authenticated access. A closed write gate, revoked generation rights or a disabled channel blocks new writes while eligible reads and local validation remain available. Model access intersects workspace visibility, user grants and key grants. A null user scope inherits access and an empty list denies all models.

| Operation | Effect |
|---|---|
| `POST /v1/generations/validate` | Local checks only. No upload, estimate or queue entry. Passing does not guarantee permission or budget. |
| `POST /v1/assets` | Protected write to private tenant storage. Returns an asset ID. |
| `POST /admin/estimate` | Live owner or admin session. Verifies identity, may stage assets and encrypt store IDs, estimates cost and checks budget. |
| Media generation POST | Live requires `Idempotency-Key` and `X-Approval`. Mock skips quotes and still enforces policy. |

For API approval, the owner provides the intended key ID in `X-Gateway-Key-Id` at estimate time. Submit with that key as Bearer. Omitting the ID creates a session quote. The single-use quote binds tenant, user, key, payload digest, model version, write epoch and account. A mismatch may consume it. Modes with indeterminate per-second costs support validation only. Draft and final require separate approval. A final needs a successful matching draft from the same tenant.

Closing the persisted gate advances its epoch and stops unsent queued or preparing tasks. Workers recheck policy before writes. An in-flight call can delay the change until commit. Accepted work continues polling and delivery. Reopening cannot restore expired or invalidated approvals.

<a id="delivery"></a>
## Asynchronous generation and delivery

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as PostgreSQL
    participant Q as Dispatch and Redis
    participant W as Workers
    participant P as Provider
    C->>A: Submit authorized request
    A->>D: Commit task, reservation, audit and outbox
    A-->>C: Task ID
    D-->>Q: Due event
    Q->>W: Task ID and version
    W->>D: Claim and recheck policy
    W->>P: Submit once
    P-->>W: Upstream ID
    W->>D: Persist ID
    W->>P: Poll known ID
    P-->>W: Result sources
    W->>D: Record verified private outputs
    C->>A: Read task
    A-->>C: Status and signed links
```

- Repeating a tenant idempotency key with matching identity, key, media and digest returns the existing task without a second reservation. Conflicts return 409, media mismatches 422. After timeouts check status first and keep the original key.
- Transaction locks protect queue capacity and UTC daily and monthly budgets. Blank means unlimited, zero means none. Reserve the Live quote or one Mock unit at enqueue time. Prefer actual cost when known. Release definite pre-submission failures and retain uncertain or submitted charges. Consult official billing for final costs.
- Dispatch interleaves tenants, taking up to 40 due events about every 220 ms. Unacknowledged events may return after eight seconds. Workers use row locks, versions, status and a 150-second lease. Instance, tenant and user concurrency caps all apply. Busy tasks wait. Queued tasks older than one hour fail on claim. CLI and downloads have separate limits. Mac development defaults to two Mock submitters and Compose to one.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> PREPARING
    PREPARING --> SUBMITTING
    SUBMITTING --> RUNNING: ID saved
    SUBMITTING --> SUBMISSION_UNKNOWN: acknowledgement lost
    SUBMISSION_UNKNOWN --> RUNNING: attach
    SUBMISSION_UNKNOWN --> FAILED: close
    RUNNING --> REVIEW: polling needs review
    REVIEW --> RUNNING: resume_poll
    RUNNING --> FAILED: provider failure
    RUNNING --> DOWNLOADING: result available
    DOWNLOADING --> DOWNLOAD_RETRY: transient error
    DOWNLOAD_RETRY --> DOWNLOADING
    DOWNLOADING --> DOWNLOAD_FAILED: stopped
    DOWNLOAD_FAILED --> DOWNLOAD_RETRY: retry_download
    DOWNLOADING --> SUCCEEDED
    QUEUED --> FAILED: expired or denied
    PREPARING --> FAILED: checks failed
    SUCCEEDED --> [*]
    FAILED --> [*]
```

API states are lowercase. Submit rechecks account, cost, approval expiry, model version, policy and draft provenance. Polling uses backoff and jitter. After lease expiry resume downloads from known sources or poll a known ID. Never resubmit an uncertain job. Investigate upstream first and attach a confirmed ID or close the local record. Closing cannot cancel upstream work.

The asset worker checks sources and media and cleans partial writes on failure. Task reads issue links valid for about five minutes under the trusted API address. `output.urls` lists all results and `output.url` selects the first. Downloads verify success, tenant-bound signature, file index and expiry. Anyone holding a valid link can use it. Never log or forward it. Read the task again to refresh expired links. Deleted files cannot be recovered by refreshing.

Check `/health` for process status, `/ready` for storage and worker health, and `/admin/provider` and `/admin/connection` separately for upstream status. Correlate request IDs with task events and audit records. The current single-host design does not provide multi-node failover, shared object storage, webhooks or automatic billing reconciliation.
