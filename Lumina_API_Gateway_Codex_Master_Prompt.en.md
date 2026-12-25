# Lumina API Gateway — Codex development master prompt

[简体中文原文](Lumina_API_Gateway_Codex_Master_Prompt.md) · **English** · [Home](README.en.md) · [Deployment prompts](docs/en/DEPLOYMENT_PROMPT.md)

> Give this document to a coding assistant when building or extending the gateway. It describes engineering requirements. For installing the existing product, use the deployment prompts. In an existing checkout, preserve implemented features and consult the current architecture and decisions before applying the original stack preferences.

## 0. Role, objective and execution

Act as lead engineer, AI infrastructure architect, full-stack developer, security engineer and operator. Build, run, integrate, test, repair and deliver Lumina API Gateway on my Mac. Inspect the repository first, write down the plan and proceed through every phase. Make reasonable engineering choices and document them. Ask only for required credentials, paid resources, external authorization, elevation or genuine blockers. Do not publish code, open public ports, spend credits, upload secrets, purchase services or deploy to production without explicit authorization.

Expose the official BytePlus Lumina CLI through a standard asynchronous REST API and management console. Support Seedance through an authorized account and dynamic model schemas. Design for Apple Silicon and Intel Macs after detecting the host, with a migration path to Linux ECS.

The core path is client or Playground → gateway authentication and validation → PostgreSQL and durable queue → submit worker → LuminaProvider → official CLI → Lumina SaaS → model → polling worker → result delivery.

Keep model execution upstream. Do not add an LLM intermediary, reverse engineer web pages, emulate cookies, use private APIs, bypass authentication or evade quotas. Stay within provider terms. Third-party distribution requires authorization. Pricing, payments, procurement and settlement are out of scope.

## 1. Resources and preflight

### 1.1 Requirements

Prefer 16 GB RAM and 30–50 GB free disk, adjusted for actual build and test needs. Use the current checkout when available. Inspect AGENTS.md, status and diffs before editing. Preserve user work and quote paths containing spaces.

Check Git, Python 3.12 or a compatible supported version, Node LTS, a local Compose engine and the official CLI. Codex can run from the desktop app or CLI. A GPU, hosted database, object storage, cloud VM, domain and GitHub are optional for local work. Only Live requires a Lumina account, authorized credentials, permitted inputs, model access and credits. Never ask the user to paste secrets into chat or source.

### 1.2 Environment checks

Detect OS, CPU, memory, available disk, package managers, runtime versions, Docker daemon, Compose, ports and network prerequisites. Report missing components and install project-local dependencies where authorized. Do not overwrite global tools or terminate unrelated services. Use [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/), [Homebrew](https://brew.sh/) and the [official Lumina CLI page](https://ai.byteplus.com/lumina/en/cli) as appropriate. Inspect installation scripts and verify releases before executing them.

### 1.3 Deployment boundaries

For native Mac development run React/Vite, FastAPI, workers and the macOS CLI on the host. Use Compose for PostgreSQL and Redis, with optional MinIO. Isolate Python and Node dependencies. Manage service identity, logs, startup, shutdown and readiness. For Linux install a compatible Linux CLI inside the correct image and isolate its credential storage. Never mount the user's entire home or reuse a macOS executable in a Linux container.

## 2. Investigate the official CLI before building the Live adapter

Read the approved CLI and [official Skill](https://lumina-cli.tos-ap-southeast-1.bytepluses.com/lumina/skill.zip), including SKILL.md, scripts/install.md, commands for auth, me, user, model, resource and credits, concepts/output-and-errors.md and references/media-generation.md. Inspect installed help and versions. Record the version, sources, sanitized commands, evidence and status in docs/CLI_CAPABILITY_MATRIX.md. Cover unattended operation, authentication expiry, schema discovery, staging, submission, polling, estimates, result URLs, errors, cancellation, concurrency and remote deployment. Mark uncertainty UNKNOWN or UNTESTED.

### 2.1 Authentication

For a supported local browser and CLI on the same Mac, verify the installed equivalents of `lumina auth login-web --output json`, `lumina me --output json` and `lumina user current --output json`. Let the operator complete authorization in the official browser. Keep credentials private, isolate HOME per workspace, verify identity and avoid switching a shared active account. Never pool accounts to bypass limits. For headless hosts use supported official key entry or a credential reference. Do not log authentication links or CLI secrets.

### 2.2 Dynamic model discovery

Check `lumina model list --video --output json`, then model detail and skill for each permitted ID. Verify media flags, types, variants, modes, required fields, enumerations, constraints, defaults and version identifiers from the actual contract. Use separate adapters for different workflows. Begin with verified single-stage Seedance text-to-video and image-to-video. Do not guess multi-stage parameters. Return explicit unsupported-mode errors. Preserve image, audio and draft/final flows already supported in the checkout.

### 2.3 Submission and polling

Check the installed contract for `lumina model run` with model ID, type, validated JSON inputs, asynchronous no-wait mode and JSON output. Query the saved provider task with `lumina model task`. These command descriptions grant no execution permission.

Parse stdout separately from redacted stderr. Account for data.id and data.status, root-level video URLs and workflows with top-level status or task_id. Handle exit codes, business errors and malformed responses separately. Capture log_id where provided. When supported, estimate the final validated input, verify authorization and credits, obtain explicit approval for the quantity and estimated consumption, submit once and poll the same ID.

### 2.4 Staging

Only stage authorized inputs using the official resource upload contract. Verify the returned store_ids, uris, accepted ID type and input slot against the specific model. Keep tenant-scoped mappings and expiry. Never substitute arbitrary client URLs or unverified media identifiers.

## 3. Architecture and stack

Use React, TypeScript, Vite, React Router and an original responsive console. Prefer FastAPI, Pydantic 2, SQLAlchemy, Alembic, PostgreSQL, Redis, structured logs, Prometheus, Swagger, pytest and Playwright. Lock dependencies. The initial design suggested Celery. This checkout uses independent Redis consumers with PostgreSQL as the authority. Keep working architecture unless a justified change is approved. Provide a local file implementation behind a storage interface. S3 and MinIO are optional.

Separate gateway access, model registry and mapping, provider adapters, durable scheduling and recovery, media delivery, tenant and key administration, telemetry, console and documentation.

## 4. Providers and Mock mode

Define a provider protocol for health_check, discover_models, get_model_schema, validate_request, prepare_resources, estimate_usage where supported, submit_task, query_task, normalize_result and normalize_error or compatible equivalents. Keep the CLI transport isolated behind the adapter. Execute fixed commands with argv, no shell, bounded output, timeouts, process cleanup, restricted environment and redaction. Never log complete commands or inputs.

Make Mock usable offline with deterministic playable media, separate data and visible labeling. Simulate success, delays, provider errors, expired authorization, uncertain submissions and download failures. Never silently fall back from Live to Mock.

## 5. Model registry and schemas

Separate public aliases from upstream IDs. Persist source metadata where safe, normalized schemas, versioned snapshots, sync time and enabled state. Support manual and scheduled refresh, preserve the last good snapshot on failure, and pin each task to a version. Use the same definition for validation, CLI mapping, Playground and API examples. Allow only verified extension fields. Reject unsupported combinations with 422. Record model access and generation evidence separately.

## 6. REST API and developer experience

Implement health, readiness, model list and detail, asset upload and lookup, asynchronous creation, paginated task list and detail, usage, administrative routes and OpenAPI. See the [current route index](docs/en/ROUTES.md). Return 202 on acceptance. Include task identity, model, mode, timestamps, status, output when available and a structured error with code, message and retryable flag. Keep upstream identities and sensitive raw responses private.

Use Bearer authentication, correlation IDs, idempotency keys, consistent HTTP codes, Retry-After, body limits, explicit CORS and pagination. Provide working curl, Python and JavaScript examples and a smoke test. Demo identifiers belong in fixtures only. If implementing webhooks, sign terminal events, assign unique event IDs, limit retries, guard outbound destinations, expose delivery state and support deduplication. Reject unsupported webhook fields explicitly.

Within a tenant, the same authorized actor, key and canonical request must return the same task on replay. Return 409 for conflicts. Enforce uniqueness at the database layer. Do not promise exactly-once upstream execution without a verified upstream guarantee.

## 7. Durable jobs and recovery

Persist QUEUED → PREPARING → SUBMITTING → RUNNING → DOWNLOADING → SUCCEEDED, plus FAILED, SUBMISSION_UNKNOWN and DOWNLOAD_RETRY. Preserve additional recovery states. Keep internal, public and upstream states distinct. Record each transition, reason and timestamp. Offer cancellation only if verified upstream.

Create tasks and outbox rows in one transaction. Replay pending events. Check state, tenant, model, idempotency, lease and lock before execution. Split submission, polling, asset transfer and recovery. Persist provider IDs, schedule next_poll_at with backoff and jitter, and release CLI capacity between checks. Validate authorized result bytes before reporting delivery.

- A timeout, crash or damaged output may follow an accepted submission. If acceptance is uncertain, retain SUBMISSION_UNKNOWN and require audited reconciliation.
- With a known provider ID, only poll that task. Retry downloads independently.
- Bound safe retries. Do not automatically resubmit on authentication, access, quota, input or content-policy failures.
- Recover expired leases and credentials. Never infer upstream failure from elapsed time or claim cancellation without evidence.

## 8. Media and network safety

Accept only permitted media and model-supported references. Check actual type, extension, size, dimensions, duration and contract constraints. Use private temporary directories, random names, safe paths, disk budgets and retention. Restrict remote retrieval to approved HTTPS destinations. Revalidate DNS, addresses and redirects. Deny loopback, private, link-local and cloud metadata addresses outside explicit test fixtures. Bound bytes, redirects and time.

Validate model, mode and Store IDs before CLI execution. Preserve provenance, required markings and watermarks. Where storage is permitted, issue short-lived tenant-scoped signed downloads. Otherwise use a permitted delivery mechanism and document expiry. Respect policy refusals. Store minimal safe audit metadata.

## 9. Database and permissions

Model tenants, users, API keys, providers, credential references, model versions, tasks, events, outbox, assets, usage and audit records. Add webhook deliveries only if supported. Use migrations, foreign keys, uniqueness constraints and indexes for ownership, task lookup and scheduling.

Use secure password hashing, administrator bootstrap, protected cookies and CSRF. Issue customer keys once, store a verifier and recognizable prefix, enforce revocation, expiry and model scope. Never expose upstream credentials, private paths or stack traces. Enforce tenancy server-side across every resource. Require explicit roles and auditing for cross-tenant administration.

## 10. Limits, scheduling and usage

Separate HTTP RPS/RPM, CLI slots, submission rate, active upstream jobs, polling and concurrent downloads. Apply global, provider, tenant and key budgets using atomic counters, leases and durable recovery. Bound queues, schedule fairly and return 429 or an explicit queued status as appropriate. Respect retry delays. Separate Mock and Live capacity. Track calls, jobs, success, failure, duration, specifications and available usage per key. Keep estimates separate from measured charges. Never invent billing figures or capacity claims.

## 11. Connected management console

Build an original responsive console with loading, empty and error states. Connect every advertised action to a real endpoint. Clearly identify simulated data.

- Overview shows traffic, queue, outcomes, latency, health and recent jobs.
- Playground renders supported modes, dynamic fields, upload slots, request preview, approval, progress, history, playback and download.
- Models shows versions, schemas, availability, refresh time and validation errors.
- Tasks supports filters, search, events, outputs and safe recovery actions.
- API Keys supports issuance, scoped access, limits, last use and revocation.
- Providers shows version, identity health, capabilities and capacity. Keep upstream authorization under the appropriate owner's control.
- Usage, Logs and Settings expose filtered metrics, redacted diagnostics and authorized configuration.
- API Documentation covers authentication, models, assets, creation, polling and errors with executable examples.

Verify desktop and mobile interactions, failed requests, key lifecycle and task ownership in a browser.

## 12. Observability

Correlate requests, tenants, tasks, providers, state changes, upstream logs, latency and error codes without logging personal data, secrets, raw commands or private URLs. Measure request rates and latency percentiles, queue depth and wait, submission, generation and delivery times, success, active tasks, polling, CLI processes, throttling and download failures. Distinguish process liveness, dependency readiness and provider health. Configure rotation, retention, alerts and resource limits.

## 13. Delivery assets

Ship sanitized environment examples and ignore rules, local infrastructure Compose, full Linux Compose profiles, pinned multi-stage non-root images, setup and service scripts, smoke tests and Make targets for doctor, setup, dev, test, smoke and down. Document a fresh Mac installation, login, ports, Mock/Live selection, backup, update, troubleshooting and Linux migration. Keep host ports loopback-only by default. Show actual configured URLs.

## 14. Test plan and evidence

Test schema validation, mapping, CLI parsing, errors, authentication, idempotency, transitions and URL checks. Integrate migrations, durable scheduling, duplicate delivery, concurrency, restarts, isolation, rate limits, upload, download, expiry, invalid credentials, timeouts and malformed responses. Use the isolated project test runner for failure injection. Exercise login → key issuance → Mock generation → polling → playback/download → usage and logs. Test reference-image handling, curl, type checks, lint, production build, responsive browser behavior and privacy safeguards.

Run Live acceptance separately. First verify authorized installation and identity, then discover capabilities. Only after separate approvals submit one text-to-video and one image-to-video job with permitted inputs, each through the gateway. Reuse these jobs for UI verification. Any additional load, quota or concurrency test requires a new scope. Record environment, count, latency, failures and observed limits. Without access or credits continue independent work and mark Live pending. Use PASSED, FAILED, NOT RUN or BLOCKED with evidence.

## 15. Milestones

### Phase 0 — Inspection and design
Inspect the environment and project, review official sources and write architecture, plan, capability matrix and decisions.

### Phase 1 — Local foundation
Set up dependencies, infrastructure, migrations, health endpoints, console shell and Mock provider. Verify startup.

### Phase 2 — Core gateway
Implement tenant authentication, registry, HTTP, media, durable jobs, delivery, logs and usage. Complete a Mock round trip.

### Phase 3 — Lumina CLI adapter
Verify installation, credentials, runner, schema mapping, staging, asynchronous submission, polling and delivery. Use sanitized fixtures where Live access is unavailable.

### Phase 4 — Console
Connect the dynamic pages to the gateway and run browser tests.

### Phase 5 — Reliability and security
Verify recovery, limits, tenant boundaries, credential handling, network safety, telemetry and responsive UI. Repair failures.

### Phase 6 — Run and verify
Run local smoke and end-to-end tests. Test Live only with authorization. Validate Linux deployment where possible. Never publish without permission.

### Phase 7 — Delivery
Document reproducible commands, sanitized evidence, tests, limitations, access URLs, versions, outstanding actions and extension points. Update progress at each phase. Never repeat an irreversible action just to gather evidence.

## 16. Definition of done

**Local MVP Complete** requires reproducible Mac startup and safe shutdown, working migrations and dependencies, tested admin login, scoped key issuance and revocation, tenant isolation, working model, generation, polling, file and usage APIs, Mock text and reference-image video flows, a connected console, adapter contract tests, safe recovery and duplicate handling, secret checks, passing builds and documented tests, OpenAPI and troubleshooting.

**Live Integration Verified** additionally requires authorized real authentication and model permissions, approved Seedance text and reference-image jobs reaching terminal states through the gateway, verified usable delivery, and observed status, error, latency and usage behavior. Keep untested claims explicit.

Production readiness requires separate distribution rights, quotas, SLA, security, storage compliance, monitoring, backups and authorized load testing.

## 17. Required documentation

Maintain README.md, AGENTS.md and the architecture, CLI capabilities, implementation plan, progress, decisions, API contract, local setup, security, deployment, test report and known limitations under docs/. Keep corresponding English guides aligned. For missing capabilities record status, reason, impact and next action. Verify documented commands. Exclude credentials and unauthorized media.

## 18. Begin

Start Phase 0 in the current repository and continue through Phase 7. Build and run the software, test it, fix defects and deliver the working Mac project with Linux migration instructions. If a manual step is required, describe the action, estimated time and reason. Continue independent work while waiting. Never consume paid generation resources without explicit confirmation.
