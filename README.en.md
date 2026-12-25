# Lumina API Gateway

[简体中文](README.md) · **English**

Use one REST API and web console for video, image and audio generation. Each customer connects their own Lumina account and issues a separate Gateway API Key for applications. The gateway checks permissions and budgets, runs asynchronous jobs and delivers results.

[Install](docs/en/DEPLOYMENT.md) · [User manual](docs/en/USER_MANUAL.md) · [Deployment prompts](docs/en/DEPLOYMENT_PROMPT.md) · [Development prompt](Lumina_API_Gateway_Codex_Master_Prompt.en.md)

## Architecture

```mermaid
flowchart TB
    UI["React console and Playground<br/>Nginx or Vite · session + CSRF"] --> API
    App["Client application<br/>Gateway API Key"] --> API
    API["FastAPI gateway<br/>Workspaces, access and budgets"]
    API <--> DB[("PostgreSQL<br/>Models, jobs and usage")]
    API <--> C[("Redis<br/>Sessions, limits and quotes")]
    DB --> D["Dispatch<br/>Sync and scheduling"]
    D --> R["Redis queues<br/>Job ID and version"]
    R --> S["Submit<br/>Recheck and submit"]
    R --> P["Poll<br/>Check progress"]
    R --> A["Asset<br/>Download and verify"]
    S --> Provider["One provider per instance"]
    P --> Provider
    Provider --> Mock["MockProvider<br/>Local test media"]
    Provider --> Live["LuminaProvider<br/>Isolated CLI → Lumina"]
    A --> Files[("Private files")]
    Files --> Download["Signed download<br/>Valid for five minutes"]
    classDef api fill:#e6f0ff,stroke:#4278b9,color:#173c70
    classDef worker fill:#e2f5ed,stroke:#39846a,color:#164f42
    classDef storage fill:#fff2dc,stroke:#b78436,color:#61420f
    class UI,App,API api
    class D,S,P,A worker
    class DB,C,R,Files storage
```

Both Redis nodes represent the same service. Workers write state to PostgreSQL. Dispatch schedules the next step. Caddy or an existing reverse proxy can terminate HTTPS for shared or separate web and API domains.

| Question | Guide |
|---|---|
| Which service owns each operation? | [Architecture and storage](docs/en/ARCHITECTURE.md) |
| How do model updates reach forms and docs? | [Model sync](docs/en/ARCHITECTURE.md#sync) |
| Which requests can spend credits? | [Validation and approval](docs/en/ARCHITECTURE.md#validate) |
| How do retries, reservations and downloads work? | [Delivery and recovery](docs/en/ARCHITECTURE.md#delivery) |
| Who can call each endpoint? | [All 51 HTTP operations](docs/en/ROUTES.md) · [API guide](docs/en/API_CONTRACT.md) |

## First installation

Install Git, Make, Bash, Python 3.9+, curl, Docker and Compose 2.20+. Start Docker and run the following commands in a terminal. If you already have the source, run only the last command from the project root.

```bash
git clone https://github.com/Thibaultzhu/Lumina-CLI.git
cd Lumina-CLI
make install
```

Choose **Auto**, **简体中文** or **English** on the sign-in screen or in the console header. Auto follows the first supported browser language and falls back to English. The wizard follows the system locale. At any prompt, enter `/en`, `/zh` or `/auto` on its own line to switch languages and repeat that question.

For a new private demo enter **demo → 1 → 1 → 1 → 8080 → y**, one answer per prompt. Choose a different free port if prompted. This starts Mock on loopback, with registration disabled. Sign in as `admin` at the printed URL. Read the initial password privately from `.local/stacks/lumina-demo/admin`. No Lumina account, GPU or manual environment edits are needed.

For self-registration, choose **2** at the registration prompt. See the [English installer walkthrough](docs/en/DEPLOYMENT.md) for all five network options, safe reruns, backups and troubleshooting. The older `make stack` command creates a separate loopback Mock project.

## Personal workspaces

1. Where registration is enabled, select **创建个人账号** (Create personal account). Each customer should use a separate account.
2. For Mock, select **连接模拟账号** (Connect simulated account). For Live, use the local browser flow on a supported Mac or sign in at [Lumina key management](https://ai.byteplus.com/lumina/en/keys). Copy the official key into the secure connection form and select **验证并绑定** (Verify and bind).
3. Check the identity, balance and model list. In **API Keys**, choose **Create key**, set a name, rate limit, expiration and allowed models, then **Issue key**. Save the one-time value securely.
4. In **Playground**, choose a dynamic model and select **本地校验** (Validate locally). This does not upload, estimate or submit. Disconnecting revokes workspace Gateway keys. Revoke official keys separately at Lumina.

## Deployment, synchronization and write controls

In **Settings**, choose an approved API base URL and a refresh interval from 60 seconds to 7 days. Model documentation, examples, Swagger and signed links use the selected base. Set `LUMINA_API_BASE` for command-line examples. The **Write access** page controls Live writes, users, separate API and Playground permissions, model access, Key expiration, daily and monthly budgets and concurrency. Changes persist across restarts.

Mock produces deterministic test media. The historical [model matrix](docs/en/MODEL_COVERAGE.md) lists 45 entries for one account. Only two Seedance 2.0 Mini videos were verified through actual generation. Availability varies by account and version.

## Native Mac development

These loopback links apply to the native development stack. For the Docker wizard use its printed addresses.

| Service | Mock | Live |
|---|---|---|
| Console | [3000](http://127.0.0.1:3000/) | [13001](http://127.0.0.1:13001/) |
| Swagger | [8000/docs](http://127.0.0.1:8000/docs) | [18001/docs](http://127.0.0.1:18001/docs) |
| Readiness | [8000/ready](http://127.0.0.1:8000/ready) | [18001/ready](http://127.0.0.1:18001/ready) |

Install Git, uv, Node.js 22, FFmpeg and Docker Desktop. Use Chrome for browser tests.

```bash
make doctor
make setup
make dev
```

Wait for both health checks to return 200. Setup creates a local Python environment, dependencies, fixtures, database and administrator. Use `pbcopy < .local/admin-mock` or `pbcopy < .local/admin-lumina` on the appropriate Mac instance, then clear the clipboard. Each mode has a separate random password.

In Mock, try **Generate** with a text prompt or a permitted PNG/JPEG reference. Inspect **History** and **Tasks** for the timeline and MP4, PNG or WAV result.

![Mock console](docs/screenshots/overview.png)

## Live integration

On a new Mac, use `make cli` for the project-local official CLI. If you need a default administrator connection, authorize with `make auth` in the official browser flow. Start the separate Live stack with `make live`. The installer checks the reviewed CLI version. Review the [CLI capability record in Chinese](docs/CLI_CAPABILITY_MATRIX.md) before changing versions.

Start with validation. Live writes are off for a fresh installation. Existing instances retain the database setting. Only enable writes when authorized. Staging files requires permission. Review the model, input, estimate and available credits before approving each submission. Workers recheck identity and cost. On a timeout, inspect Tasks and Logs before retrying.

## Operations

| Goal | Command |
|---|---|
| Native Mock or Live | `make dev` or `make live` |
| Stop native stacks, preserve volumes | `make live-down && make down` |
| Native backups | `scripts/backup.sh` or `LIVE=1 scripts/backup.sh` |
| Inspect local logs privately | `tail -f .local/mock/api.log` or the corresponding Live directory |
| Mock smoke test | `make smoke` creates, polls, downloads and decodes a fixture, then revokes its key |
| Isolated tests and frontend checks | `make test` |
| Browser tests with local Mock running | `make e2e` leaves test records |
| Installer tests | `make test-install` |

Exclude credentials, environment files, local state, volumes, backups and customer media from distribution. The [security record](docs/SECURITY.md), [test history](docs/TEST_REPORT.md), [known limitations](docs/KNOWN_LIMITATIONS.md) and [progress log](docs/PROGRESS.md) are maintained in Chinese. Public certificate issuance, independent Linux Live operation and production capacity require separate verification.
