# Standalone deployment guide

[简体中文](../DEPLOYMENT.md) · **English** · [Home](../../README.en.md) · [Deployment prompts](DEPLOYMENT_PROMPT.md) · [User manual](USER_MANUAL.md)

## 1. Prepare the host

Use a Mac or Linux host you administer. Start Docker Desktop on Mac or the local Docker engine on Linux. The wizard uses a local Unix socket. It does not deploy through a remote Docker context. Install Git, Make, Bash, Python 3.9 or later, curl and Compose 2.20 or later. BuildKit needs access to Docker Hub, Debian, npm and PyPI. Live additionally requires the official CLI distribution for the target platform. Allow disk space for images and retained media. Host sleep interrupts service.

```bash
git --version
make --version
bash --version
python3 --version
curl --version
docker compose version
docker info --format '{{.ServerVersion}}'
```

Resolve daemon or permission errors before continuing. Use your normal Git credential manager if access is required. Never put a token in a clone URL.

## 2. Clone and install

```bash
git clone https://github.com/Thibaultzhu/Lumina-CLI.git
cd Lumina-CLI
make install
```

For an existing checkout start in the directory containing Makefile. If Make is missing, use `python3 scripts/install.py`. The wizard follows the system locale. At any prompt, enter `/en`, `/zh` or `/auto` on its own line to switch languages and repeat that question. To force a language from startup run `LUMINA_LANG=en make install` or `LUMINA_LANG=zh make install`. Auto checks LC_ALL, LC_MESSAGES and LANG in order, then macOS preferred languages if none are set. Chinese locales select Simplified Chinese. All others use English. Your choice applies to this wizard run only. Switching never approves deployment or changes confirmation tokens. Press Enter for the displayed default. The final prompt defaults to cancel.

| Prompt in order | What to enter | Example |
|---|---|---|
| Instance suffix | Unique suffix, 1–31 characters. Lowercase letters, digits and hyphens. Start with a letter or digit | demo |
| Provider | 1 Mock, 2 real Lumina with writes initially disabled in a new database | 1 |
| Registration | 1 private with registration disabled, 2 SaaS with self-registration | 1 |
| Entry point | 1 local, 2 LAN HTTP, 3 public HTTPS, 4 existing proxy, 5 local HTTPS rehearsal | 1 |
| Access port | Free port 1024–65535 for options 1, 2 or 5 | 8080 |
| Confirm startup | Check the summary. Enter y for local, existing proxy or rehearsal. LAN and PUBLIC have separate confirmations | y |

For a first trial enter **demo → 1 → 1 → 1 → 8080 → y**. Use another free port if needed. Expect a build, container health checks, readiness and endpoint verification. Use the printed addresses. Only the example above uses http://127.0.0.1:8080 by default.

The installer creates private instance files in `.local/stacks/lumina-demo`, generates random secrets, selects local ports, configures trusted addresses, cookies and CORS, validates Compose, migrates the database and initializes an administrator. It leaves system DNS, trust, firewall rules and existing proxies unchanged.

## 3. Choose an entry point

### 1 — Loopback

Web and API use the same origin. The address works only on this machine. Use this option for the introductory exercise. Do not distribute a localhost link to remote users.

### 2 — Trusted LAN

Mock only. Choose the assigned private IPv4 reachable from the client network. Avoid unrelated virtual, VPN and Docker interfaces. If detection fails, enter an actual local interface address. Choose a free port and enter LAN only after verifying authorization. Restrict the firewall to trusted clients. HTTP is unencrypted. Use test accounts only, avoid Internet forwarding and use option 4 with trusted TLS for real credentials.

### 3 — Managed public HTTPS

1. Obtain control of the actual domain, DNS records and permission to publish and request certificates. Rehearse locally first. Plan registration protection, monitoring, backups and rate limits.
2. Create one A record pointing at the public ingress IPv4. For separate hosts create both A records on that same address. The wizard expects the local resolver to return exactly the confirmed address for each name. For multiple addresses, AAAA, CDNs or external load balancers use option 4.
3. Ensure TCP 80 and 443 are free and reachable through the host firewall, cloud security group and router. Behind NAT forward both to this host. Shared carrier addresses may not accept inbound connections.
4. An optional y sends a lookup to api.ipify.org. It can see your source IP. The detected outbound IP does not prove inbound access. Confirm or manually enter the public ingress IPv4. Enter lowercase bare hostnames without ports, schemes or paths. Leave the API name unchanged for a shared origin.
5. If DNS fails, correct it and enter r to retry or q to exit. Only enter PUBLIC when permitted to bind all IPv4 interfaces and request publicly trusted certificates. Caddy manages renewal while running. Preserve edge_data and edge_config and keep DNS and inbound access working. See [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https).
6. The installer checks TLS locally using the target hostname and system trust. Independently verify the site and /ready from another network. Confirm that renewal and exposure meet operational requirements. A failed verification may leave services listening. Use the approved stop procedure when necessary.

### 4 — Existing reverse proxy

Enter the full HTTPS Web origin, for example `https://app.example.org`. Serve the UI at the root. Accept the same API origin or enter a separate URL such as `https://api.example.org/gateway` without /v1. Prefer same-site origins. Some browsers restrict cross-site cookies even with Secure and SameSite=None.

The wizard maps ports to loopback and generates `.local/stacks/lumina-demo/nginx.locations`. Review and merge each location into the indicated TLS server. Back up the original configuration, run `nginx -t` and reload through the approved process. Preserve existing certificates and renewal. An external proxy container or machine needs a protected route to the upstream services.

Strip the API prefix once. Reject unknown hosts, clear untrusted forwarding headers and avoid logging signed query strings. Configure upload limits and timeouts. The initial external check may fail until the proxy is ready. Rerun with the same suffix afterward. The server uses trusted deployment settings for published links. The browser uses UI_API_URL or its own origin.

### 5 — Local HTTPS rehearsal

Enter **rehearsal → 1 → 2 → 5 → 8443 → y** with a fresh suffix. This creates a Mock project with registration enabled. Caddy uses an internal CA for lumina.test and api.lumina.test. It publishes only on loopback and does not change hosts or install trust. Wait for certificate export before checking readiness.

```bash
curl -q --noproxy "*" --cacert .local/stacks/lumina-rehearsal/root.crt --resolve api.lumina.test:8443:127.0.0.1 https://api.lumina.test:8443/ready
```

Optional browser access requires Google Chrome, Node.js 22 and npm. In a clean checkout install the frontend dependencies. Substitute your actual suffix throughout.

```bash
npm --prefix frontend ci --no-audit --no-fund
node frontend/acceptance.mjs rehearsal --open
```

The script first verifies TLS with the instance CA, then pins the two public keys and local hostname mappings in an isolated Chrome process. Close the rehearsal window to exit. External CDN resources may be unavailable.

Only with permission to create a simulated account, key and Mock video and image jobs, run `node frontend/acceptance.mjs rehearsal --mock`. With separate authorization to stop and restart this disposable project, use `--mock-restart` instead. Expect PASS isolated Mock. Test records stay in the project. After interruption check temporary key revocation and stop the test project as needed.

For the optional signed MP4 integration test use a fresh virtual environment if one does not exist. This creates a Mock video job and revokes the test key.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install httpx
.venv/bin/python scripts/check-install.py rehearsal
```

## 4. Sign in and verify

Use `admin` and the private initial password in `.local/stacks/lumina-demo/admin`. On a trusted Mac use `pbcopy < .local/stacks/lumina-demo/admin` and clear it with `printf '' | pbcopy` after pasting. Never send the value to another person or an AI assistant.

Open the console, Web /docs and the API /health, /ready, /swagger and /openapi.json. Verify the first servers URL and model examples. Use the [validation exercise](USER_MANUAL.md) on local Mock. For Live use another suffix and provider option 2. Bind individual official keys over trusted HTTPS. Verify the database write gate. Do not generate as a health check.

```bash
export STACK_PROJECT=lumina-demo STACK_MODE=mock
bash scripts/stack.sh ps
# Only when authorized to stop this instance
bash scripts/stack.sh stop
```

For Live set STACK_MODE to lumina. Stopping preserves configuration and volumes.

## 5. Rerun, upgrade and restore

Use `make install` with the original suffix and confirm the saved settings. Select 1 to reuse images. If setup failed before creating the administrator file, the installer may rebuild. A name conflict, changed configuration, unexpected permissions or missing original volumes can block a rerun. Verify the Docker context and original backup. For a different topology use a new suffix and a migration plan.

Before upgrading record `git rev-parse HEAD`, review `git status --short`, disable writes, drain jobs and record any uncertain submissions. Stop external access when approved. The following backup procedure stops application services. Replace the project and provider, use a private terminal, verify each step and store an encrypted copy off-host. The archives contain keys, credentials and private media.

```bash
(
set -eu
export STACK_PROJECT=lumina-demo STACK_MODE=mock
export GATEWAY_ENV_FILE=".local/stacks/$STACK_PROJECT/.env"
stack_compose() {
  if test -f ".local/stacks/$STACK_PROJECT/edge.yml"; then
    set -- -f ".local/stacks/$STACK_PROJECT/edge.yml" "$@"
  fi
  docker compose -f docker-compose.yml --env-file "$GATEWAY_ENV_FILE" -p "$STACK_PROJECT" --profile "$STACK_MODE" "$@"
}
umask 077
backup=".local/backup/$STACK_PROJECT-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p ".local/backup"
mkdir "$backup" || exit 1
if test -f ".local/stacks/$STACK_PROJECT/edge.yml"; then
  bash scripts/stack.sh stop
  stack_compose up -d --wait --no-build postgres
fi
stack_compose stop web dispatch submit poll asset "api-$STACK_MODE"
stack_compose exec -T postgres pg_dump -Fc -U lumina lumina > "$backup/db.dump"
stack_compose exec -T postgres pg_restore --list < "$backup/db.dump" > "$backup/contents"
stack_compose run --rm -T --no-deps --user 0 --entrypoint tar "api-$STACK_MODE" -czf - /gateway/.local /opt/cli/.byteartist-cli/credentials > "$backup/private.tgz"
tar -czf "$backup/instance.tgz" ".local/stacks/$STACK_PROJECT"
if test -f ".local/stacks/$STACK_PROJECT/edge.yml"; then
  for volume in edge_data edge_config; do
    docker volume inspect "${STACK_PROJECT}_$volume" >/dev/null
    docker run --rm --network none -v "${STACK_PROJECT}_$volume:/snapshot:ro" --entrypoint tar caddy:2-alpine -czf - -C /snapshot . > "$backup/$volume.tgz"
  done
fi
for archive in "$backup"/*.tgz; do tar -tzf "$archive" >/dev/null; done
printf "Backup checked %s\n" "$backup"
)
```

After a verified backup, stop the old stack. On a clean main branch use `git pull --ff-only origin main` or check out a reviewed revision. Run `make install` with the same suffix and choose 2 to rebuild. Verify health, login, models, historical jobs and downloads before restoring any previously authorized write access.

For rollback preserve the failed instance. Restore matching code, configuration, original SECRET, media, credentials and volume snapshots in an isolated Docker environment. Restore a logical dump into an empty database. Prevent external submissions and public edge startup during recovery. Check migrations, tenant separation and pending work before switching traffic. Do not mix old workers with migrated data or delete the original volumes.

## Troubleshooting

| Symptom | Action |
|---|---|
| Missing Docker or curl | Check the daemon, socket permissions, current context and installed tools |
| Port occupied | Pick another local port or option 4 for an existing public proxy. Never kill unrelated services |
| Build failed | Check disk space, registry access, proxy and credential helper. Retry with the same suffix |
| DNS mismatch | Check A, AAAA, caches, split DNS, CDN and NAT |
| TLS pending | Check hostname, time, CAA and firewall. Preserve certificate volumes and allow automatic retries |
| Healthy containers but failed external check | Check runtime.js, upstream Host, API prefix and trust chain. Verify which ports remain open |
| Missing configuration or volumes | Restore the correct project backup and Docker context. Do not edit the manifest to bypass protection |

The older `make stack` flow uses lumina-standalone-mock and separate private files. Native Mac processes use `make dev` and `make down`. Do not mix their credentials or backups. See the [Chinese operations appendix](../DEPLOYMENT.md) for legacy manual Compose, Mac backups, monitoring and Linux-specific commands.
