# Lumina deployment prompts for AI assistants

[简体中文](../DEPLOYMENT_PROMPT.md) · **English** · [Home](../../README.en.md) · [Deployment guide](DEPLOYMENT.md) · [User manual](USER_MANUAL.md)

Use these prompts with a terminal-based assistant that has access to your checkout and the target Docker engine. Copy the filled parameter block and the **main prompt** into one request. Append a scenario or recovery prompt when relevant. Never include passwords, keys or tokens. For building the software itself, see the [development prompt](../../Lumina_API_Gateway_Codex_Master_Prompt.en.md).

## Parameters

| Name | What to provide | Safe default |
|---|---|---|
| PROJECT_DIR | Source directory containing Makefile. Quote paths with spaces | Current directory |
| INSTANCE | 1–31 characters. Start with a lowercase letter or digit. Hyphens allowed afterward | demo |
| PROVIDER | 1 Mock, 2 Live | 1 |
| REGISTRATION | 1 private, 2 SaaS with self-registration | 1 |
| ENTRY | 1 loopback, 2 LAN HTTP, 3 automatic public HTTPS, 4 existing proxy, 5 local TLS rehearsal | 1 |
| PORT | Free port for options 1, 2 and 5 | 8080 or 8443 for rehearsal |
| ADDRESS | Assigned LAN IPv4 or confirmed public ingress IPv4 | Unused |
| WEB / API | Bare hostnames for 3, full HTTPS URLs for 4. Leave API blank for the same endpoint | Automatic |
| OUTBOUND_IP_LOOKUP | Permission to contact api.ipify.org | No |
| AUTHORIZATION | Target machine, allowed operations, scope and duration | Local Mock only |
| EXISTING | How to handle an existing instance | Inspect only until approved |
| ACCEPTANCE | What tests may run | Health, docs and local validation only |

## Example parameter block

```text
PROJECT_DIR=current directory
INSTANCE=first-demo
PROVIDER=1
REGISTRATION=1
ENTRY=1
PORT=8080
ADDRESS=unused
WEB=automatic
API=automatic
OUTBOUND_IP_LOOKUP=no
AUTHORIZATION=Create and start one new loopback Mock instance on this machine for this session. No public exposure.
EXISTING=Report an existing instance and leave it unchanged.
ACCEPTANCE=Check health and OpenAPI. Skip authenticated tests if no credential is available.
```

## Main prompt

```text
Deploy and verify Lumina API Gateway on the machine specified above. Use the safe defaults for omitted parameters. Perform the work and report observed results.

1. Inspect the project and environment.
Enter PROJECT_DIR. Read AGENTS.md, README.en.md, docs/en/DEPLOYMENT.md, docs/en/USER_MANUAL.md, docs/KNOWN_LIMITATIONS.md, Makefile, scripts/install.py, scripts/stack.sh and docker-compose.yml. Check git status, origin and commit. Preserve local edits. If source is missing, clone only the confirmed repository into an empty directory. Check Python 3.9+, Bash, Git, Make, curl, Docker Engine, Compose 2.20+, disk space, Docker context and ports. Use the target host's local Docker socket. If privileges or repository access are missing, describe the exact gap and ask the operator to authenticate locally. Never ask for plaintext credentials.

2. Check scope before acting.
The project name is lumina- followed by INSTANCE. Look for conflicting directories, containers, volumes, networks and existing proxies. Do not take over another installation, edit the root .env, reveal secrets or copy CLI credentials. Use docker compose config -q for configuration checks. Do not print passwords, tokens, signed URLs, raw requests, sensitive logs or customer media. By default prohibit real uploads, estimates, generation, write tests and Live load tests. Do not change the database write gate.
Verify explicit authorization before exposing LAN or public ports, modifying DNS, obtaining public certificates, enabling remote registration, changing a proxy, installing system trust, stopping services, upgrading or performing destructive operations. Without that scope do not enter PUBLIC or LAN, alter security groups or bypass the wizard. Check whether resuming may renew certificates or process existing jobs. Do not query an external IP service by default. Do not substitute another publishing method without approval.

3. Run the installer.
Run LUMINA_LANG=en make install. Enter /en at any prompt to switch to English if needed. Language changes never count as deployment consent. Prefer a fresh suffix. Confirm the instance name, provider, registration, endpoints and permission at the summary. Enter y for a local installation or rehearsal only if authorized. Handle existing instances according to EXISTING. Preserve volumes, configuration and credentials. Reuse images by default on rerun. If DNS fails, report the exact prerequisite. Use r to retry after it is fixed. With an existing proxy, explain the generated nginx.locations and leave application to the authorized operator. On failure, check what was saved and which services are listening before retrying the same suffix. Never reset the whole environment.

4. Verify the result.
Set STACK_PROJECT to the full project name and STACK_MODE to mock or lumina. Run bash scripts/stack.sh ps. Check web, PostgreSQL, Redis, API, dispatch, submit, poll, asset and edge where applicable. Read /runtime.js from Web. Check /health, /ready, /swagger and /openapi.json at the API base. Verify the canonical base, prefix, model examples, CORS and cookies. Remote examples and downloads must not point to the client machine's localhost. In rehearsal use the printed --resolve and --cacert options. Never disable TLS verification with -k.
Only if authorized and a secure credential channel is available, check /v1/models, a dynamic model document and POST /v1/generations/validate. Expect valid=true and submitted=false. Do not create keys or jobs outside the approved scope. Mark skipped checks NOT RUN. Never display full signed download addresses.
Report container readiness, proxy reachability, public reachability, account synchronization and real generation separately. Do not claim Internet access without independent external evidence. Never generate to prove success without explicit approval.

5. Deliver.
Report the commit, project name, Mock or Live, registration, Web and API endpoints, administrator username and password file path only, checks performed, exposed ports, outstanding DNS or authorization steps, untested areas and commands to stop or resume. Use PASSED, FAILED, BLOCKED and NOT RUN. State whether any real upload, estimate or generation occurred. On failure describe remaining services and data. Never run down -v, delete volumes, overwrite configuration or force-push.
```

## Scenario add-ons

### Personal trial or team demo

```text
For a personal trial use PROVIDER=1, REGISTRATION=1 and ENTRY=1. Bind only to loopback. For a registration demo use a separate new instance with REGISTRATION=2, still on loopback. Skip official authorization. Show where to find Playground and API Keys without asking me to share a key.
```

### LAN and multiple network interfaces

```text
Use ENTRY=2 and Mock only. Distinguish interface types, exclude unrelated VPN and container networks and confirm that ADDRESS is an assigned private IPv4. Verify the trusted subnet and LAN authorization. Bind only that address. No public forwarding. If real credentials or remote Live access are needed, stop before plaintext deployment and describe the requirements for option 4 with trusted HTTPS.
```

### Public domain and SaaS

```text
Prepare ENTRY=3. WEB=app.example.org and API=api.example.org are examples only. Confirm control of the actual names, A and AAAA records, NAT forwarding, firewall and availability of TCP 80 and 443. Confirm REGISTRATION=2 separately for self-service access. List each public port, hostname and certificate operation and stop before any unapproved action. Do not modify DNS or an existing proxy without explicit permission. After installation check the Caddy volumes, renewal prerequisites and how to verify from another network.
```

### Existing reverse proxy and API prefix

```text
For ENTRY=4 confirm the real endpoints. Examples are WEB=https://app.example.org and API=https://api.example.org/gateway. Explain which existing TLS server receives each generated location. Preserve certificate renewal, access rules and rate limits. Only with approval back up the proxy configuration, test its syntax and reload using the established procedure. Verify /gateway/openapi.json and /gateway/ready with exactly one prefix. If the proxy is pending, report internal health separately.
```

### Full first-customer acceptance on an approved disposable Mock instance

```text
Use a new clone and fresh instance. Record main SHA, OS, tools, clean checkout and first-run results. Do not reuse another installation's state, accounts, CLI, virtual environment or browser profile. Report image cache use.
Set ENTRY=5, PROVIDER=1, REGISTRATION=2 and a new suffix. Follow the English deployment guide for TLS verification after the wizard finishes. Check Node.js 22, npm and Google Chrome. Run npm --prefix frontend ci --no-audit --no-fund in the clean checkout. For interactive use, run node frontend/acceptance.mjs rehearsal --open with the actual suffix.
Only with explicit permission to create a simulated account, temporary key and Mock video and image tasks, run node frontend/acceptance.mjs rehearsal --mock with the actual suffix. If also authorized to stop and restart that exact instance, use --mock-restart instead. Verify denials, task delivery, key revocation and persistence as applicable. Otherwise stop after read-only checks. Record failure stages without disclosing secrets. Report retained test accounts and jobs. Stop only the approved test instance and preserve volumes. Never use this flow on Live. Separate local simulation from real Linux, public certificates and official account evidence.
```

### Local HTTPS rehearsal

```text
Use ENTRY=5, INSTANCE=rehearsal, PROVIDER=1 and PORT=8443. Use only .test names and the container's internal CA. Confirm loopback-only publishing. Verify both names with --cacert and --resolve. Do not install trust, edit hosts, contact production ACME or run job-creating scripts without separate Mock authorization.
```

## Diagnosis and recovery prompts

### Interrupted installation or port conflict

```text
Identify the failed stage with read-only checks of Docker, disk space, image access and port ownership. Do not print raw logs. Check whether install.json, the initial admin file, volumes and containers exist. If configuration was never saved, suggest a free port. Otherwise coordinate releasing the port and retry the same suffix. Do not kill unrelated processes. Recheck endpoints and readiness.
```

### DNS, certificates or cookies

```text
Separate local DNS, external DNS, NAT loopback, firewall, CAA, TLS chain and proxy routing. Check hostnames, certificate expiry, persistent Caddy storage and renewal ownership. Verify Secure, SameSite, Origin and runtime.js. Do not disable verification, remove CA volumes or repeatedly request public certificates. If a failed installation still listens, explain the exposure and check shutdown authorization.
```

### Upgrade, backup and rollback

```text
Record the commit, images, migrations, gate and pending jobs. Check backup coverage for configuration, database, media, credentials and certificate volumes. Confirm scope before downtime or upgrade. Restrict access and encrypt off-host backups. Rehearse restoration in an isolated empty database with external submissions, real authorization reuse and public edge startup disabled. Check readability, version compatibility and integrity. Stop if the original SECRET or volumes are missing. Never overwrite the original database. Switch traffic only after approval and document the rollback path.
```
