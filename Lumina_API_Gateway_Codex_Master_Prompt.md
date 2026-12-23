# Lumina API Gateway — Codex 主开发提示词（macOS Local-first）

> 将本文件全文交给 Codex，或在本地项目中让 Codex 读取本文件并执行。本文是完整工程任务说明，不是只供讨论的概念方案。项目从空仓库开始，也允许接续已有代码。

## 0. 你的角色、目标与执行方式

你是本项目的 Lead Software Engineer、AI Infrastructure Architect、Full-stack Engineer、Security Engineer 和 DevOps Engineer。负责从零搭建、开发、联调、实测、修复并交付完整的 Lumina API Gateway。

不要只回复架构、计划、代码片段或静态页面。实际操作当前项目文件，完成可运行代码、数据库迁移、配置、自动化测试和部署文档。先调查环境，编写计划，再连续实现各阶段。能合理决定的工程细节自主决定并记录，不要每个小问题都询问我；只有缺少真实凭证、需要付费/消耗资源、涉及外部授权、权限提升或确实无法解决的阻塞时才请求必要信息。不得擅自进行真实计费生成、开放公网端口、上传私有代码、提交凭证、购买服务或发布生产环境。

本项目优先在我的 Mac 上完成本地开发和运行，暂时不需要 GitHub 仓库、云服务器、独立 GPU、域名或支付系统。以 macOS Apple Silicon/Intel 均可运行的方案为目标，先检测真实机器架构，不要假定是 M 系列。代码及 Docker 化设计应允许后续迁移到 Linux ECS。

产品名称：**Lumina API Gateway**。产品目标：通过 BytePlus 官方 Lumina CLI、授权账号及动态模型 Schema，将 Seedance 等视频生成能力封装为自建的、标准化的异步 REST API 和管理控制台，形成从请求到生成结果交付的闭环。后续可扩展为多模态 AI Aggregator。

**核心链路**

Client / Playground → Gateway → Authentication / Validation → PostgreSQL + Durable Queue → Submit Worker → LuminaProvider → Official Lumina CLI → Lumina SaaS → Seedance → Polling Worker → Result Delivery → Client / Webhook。

约束：不自己部署模型，不使用 GPU，不增加 LLM Agent 中转每次请求，不逆向网页、不模拟 Cookie、不调用未公开私有接口、不绕过上游配额或认证。真实生成必须基于服务提供方允许的使用范围；第三方 API 分发只有取得明确授权才上线。当前开发不讨论采购折扣、支付、价格、利润、结算或员工优惠。开发阶段仅需本地 PoC 和经授权的联调。

## 1. 本机资源与启动前检查

### 1.1 本机需要的资源

- macOS、可用终端、网络连接；优先 16 GB RAM，建议预留约 30–50 GB 磁盘，具体根据实际安装体积和测试需求调整。
- 本地工作目录，建议 ~/Projects/lumina-api-gateway；若当前目录已有项目，则保留现有文件、先检查 Git diff 和 AGENTS.md，不覆盖用户修改。
- Git、Python 3.12（或与依赖兼容的当前稳定版本）、Node.js LTS、Docker Desktop（或可兼容运行 Docker Compose 的本地引擎）、官方 Lumina CLI。
- Codex CLI 或 Codex 桌面应用。用户可用 ChatGPT 账号完成 Codex 登录。
- 真实联调时才需要 Lumina SaaS 账号、通过官方流程获得的凭证，以及少量用户拥有使用权的测试文字/图片素材、可使用的模型权限和额度。
- 不需要提前准备 GPU、云数据库、对象存储账号、云服务器或 GitHub。无需要求用户在聊天或源码中提供真实密钥。

### 1.2 环境自检

实际运行命令检查系统版本、uname -m、磁盘可用空间、git/python/node/docker/docker compose/lumina 的版本，以及 Docker 是否运行、项目目录是否可写、需要的 localhost 端口是否占用、官方安装资料/依赖仓库是否可达。

缺少依赖时先给出具体缺失项、安装方式及影响，使用可信官方安装源；若需要用户授权全局安装或启动 Docker Desktop，直接提出最少必要操作。绝不自动覆盖现有 CLI 安装、全局配置或其他项目目录。不关闭系统安全保护。安装后重新验证，不通过就报告真实错误。

可参考官方入口：
- Codex CLI：https://learn.chatgpt.com/docs/codex/cli
- Docker Desktop Mac：https://docs.docker.com/desktop/setup/install/mac-install/
- Homebrew：https://brew.sh/
- Lumina CLI：https://ai.byteplus.com/lumina/en/cli
- 官方 Skill：https://lumina-cli.tos-ap-southeast-1.bytepluses.com/lumina/skill.zip

如果尚未创建本地仓库，在目标目录内 git init。不要自动发布到远端，不要提交未经检查的密钥、测试资产或数据库卷。

### 1.3 开发模式与容器边界

**Mac 开发模式（默认）**：React/Vite、FastAPI、Worker 和官方 macOS Lumina CLI 在宿主 macOS 上运行；PostgreSQL、Redis、MinIO（可选）用 Compose 运行。用项目级脚本启动/停止宿主服务，并以 PID/健康检查管理。Python 用隔离虚拟环境，Node 用锁定依赖。所有服务默认绑定 127.0.0.1。若端口冲突，以记录在配置中的替代端口运行，不能擅自杀死其他进程。

**Linux 容器模式（最终交付）**：全套 Docker Compose，独立 Linux Worker 镜像通过官方方式安装与容器架构对应的 Linux Lumina CLI；不可复制 macOS 二进制到 Linux 镜像，不共享 macOS 活动凭证目录。真实模式和模拟模式配置分离，密钥运行时注入。多架构构建与 Linux 远程部署属于后续验证事项，不能把未执行的 Linux 测试报告为通过。

## 2. 官方 CLI 技术调查（先于真实 Adapter）

下载官方 skill.zip 到私有临时目录，检查压缩包来源及结构。遵循官方安装协议及完整性校验。仅当需要安装且得到必要授权时执行官方安装脚本；应明确目标 Skill 目录，避免覆盖已有文件。安装完成后根据实际 CLI 版本重新读取对应文档和命令 help。

阅读并整理以下文件：
- SKILL.md
- scripts/install.md
- commands/auth.md
- commands/me.md、commands/user.md
- commands/model.md
- commands/resource.md
- commands/credits.md
- concepts/output-and-errors.md
- references/media-generation.md

用 lumina install --output json 确认实际安装记录及文档路径，用 lumina version 和 lumina --help 以及相关子命令 --help 确认版本、语法。动态 Schema 优先于旧版静态示例。不要自行推断未确认的模型 ID、模式、字段、默认值或状态枚举。

在 docs/CLI_CAPABILITY_MATRIX.md 记录每项能力的依据、实际版本、已读文档、执行命令（脱敏）、是否已实测及证据：
认证、无交互执行、模型发现、动态 Schema、异步提交、任务查询、资源暂存、估算用量、错误格式、超时、取消、结果 URL、授权失效、并发行为、远程部署适配。未确认的能力明确标为 UNKNOWN / UNTESTED。

### 2.1 账号授权

本机浏览器和 CLI 位于同一 Mac 时，可用官方命令：

```bash
lumina auth login-web --output json
lumina me --output json
lumina user current --output json
```

如运行在远程容器环境，官方文档描述了 copy-key 授权方式和 auth set-api-key。必须遵循当前官方 CLI 认证流程，由用户在官方页面授权，安全注入凭证，不在当前聊天、Git 或日志中回显密钥。

凭证应由 Mac 本地 CLI 的受控配置或运行时 Secret 管理，后端只保存 credential_ref。API Key 注入和认证是管理员操作，绝不让普通客户访问。保护本地配置权限，永不在命令日志中记录真实凭证。若采用隔离 Worker 目录，需要验证官方 CLI 如何解析 HOME/配置位置，禁止并发切换共享默认活动账号。不建立账号池来规避配额。

### 2.2 模型发现与动态 Schema

官方已公开的命令形式参考：
```bash
lumina model list --video --output json
lumina model detail "$MODEL_ID" --video --output json
lumina model skill "$MODEL_ID" --video --output json
```

读取实际返回的动态模型文档及真实字段。模型列表不等同于完整能力。支持模式、允许分辨率、时长、素材输入位置和结构、枚举、必填条件、互斥关系按目标模型验证。

初版只实现当前账号真正开放并已确认的单阶段 Seedance 文生视频及图生视频模式。复杂多阶段（例如 Seedance 2.5 某些草稿/最终工作流）只有在已解析对应 schema 与状态时才启用；未支持的模式明确返回 422/具体错误，不猜测默认值。其他图像、音频能力可留 Adapter 接口，非 MVP 阻塞项。

### 2.3 异步提交与查询

已公开命令形式参考（具体参数以版本和动态 Schema 为准）：
```bash
lumina model run "$MODEL_ID" --type "$GENERATION_TYPE" \
  --inputs "$INPUT_JSON" --no-wait --output json
lumina model task "$PROVIDER_TASK_ID" --output json
```

官方文档描述提交响应 data.id（上游任务 ID）和 data.status；普通完成任务可能直接返回根级 video URL，部分工作流可能采用根级 status / task_id 等特殊结构。必须基于真实结构做分支解析，不假定所有命令均有 data。单行 JSON 只解析 stdout，stderr 独立处理、脱敏。记录上游 log_id（存在时）。对非零退出码、业务错误码和格式异常分别处理。

若当前模型支持 estimate，使用最终已校验的输入估算；真实测试前检查可用权限、额度，由用户确认具体生成数量和消耗。不得擅自扣费或为了测试重复发起生成。确认后只创建一次，持续查询同一任务，直到终态。

### 2.4 素材暂存

```bash
lumina resource upload ./reference.jpg --output json
```

官方文档表明返回 store_ids 与 uris；具体模型输入使用其动态定义要求的 Store ID，而不是自行拼接的 URI/网页媒体库资产 ID。对模型媒体对象使用经文档确认的 id_type 与槽位，不把任意 URL 直接透传为模型内参。暂存文件和账号范围关联，禁止跨租户复用私有素材。

## 3. 产品架构与技术栈

建议技术栈（如须修改，在 docs/DECISIONS.md 记录取舍）：
- React + TypeScript + Vite、React Router，成熟 UI 组件库及图表组件（原创视觉设计）。
- FastAPI、Pydantic 2、SQLAlchemy、Alembic、PostgreSQL。
- Redis + Celery（任务执行与调度）；PostgreSQL 是任务事实来源，不依赖 Celery result backend 作为唯一状态。
- Python 安全子进程执行（asyncio 或受控同步执行，按 Worker 模型选择）。
- S3 兼容对象存储接口 + 本地文件存储实现，MinIO 可选。
- Pytest、真实数据库集成测试、前端 TypeScript 检查与浏览器 E2E（优先 Playwright）。
- 结构化日志、Prometheus 指标、OpenAPI / Swagger。
- macOS 原生脚本、Docker Compose、可选生产 Nginx 配置。
- 依赖锁定；如版本不兼容需调整并验证。

模块：
1. API Gateway / Auth / Validation / Rate Limiter。
2. Model Registry、Schema Synchronizer、Request Mapper。
3. Provider Interface、MockProvider、LuminaProvider、CLI Runner。
4. Durable Task Management、Outbox、Scheduler、Workers、Recovery。
5. Media Service、Object Storage、Result Delivery、Webhook。
6. Tenant / User / API Key / Provider Credential Management。
7. Usage / Logs / Metrics / Health。
8. Management Console + Playground + API Documentation。

推荐目录：
```text
lumina-api-gateway/
  frontend/
  backend/
    app/
      api/ core/ models/ schemas/ providers/
      services/ workers/ storage/ security/
    tests/
    alembic/
  scripts/
  deploy/
  docs/
  fixtures/
  docker-compose.yml
  docker-compose.infra.yml
  .env.example
  Makefile
  README.md
  AGENTS.md
```
在 AGENTS.md 记录项目工作规范、测试/构建命令、密钥规则与目录职责。为未来 ModelArk 等合法 Provider 预留接口，不实际引入额外上游。

## 4. Provider Adapter 与模拟模式

Provider 统一接口至少包含：
- health_check / discover_models / get_model_schema
- validate_request / prepare_resources / estimate_usage（能力允许时）
- submit_task / query_task / normalize_result / normalize_error

定义独立内部请求、提交响应、查询状态、错误结构和 provider capability flags。对 Provider ID、模型和版本、账号授权、内部任务 ID 与上游任务 ID、素材索引做完整映射。

MockProvider 是确定性、可控、可注入故障的本地测试上游。要有可独立运行的 mock CLI fixture，用真实 subprocess runner 验证 JSON、非零退出码、stderr、超时、根级结果和 envelope 等契约。可提供自制或有授权的短测试视频样本，用于真实 HTTP 文件传输验证。模拟模式及数据在 API 和 UI 明确标识 MOCK，不声称为 Seedance 生成。

模拟场景：成功、排队、执行中、失败、不可重试错误、提交超时、查询超时、限流、无效凭证、素材上传失败、结果下载失败、异常 JSON、进程退出、Worker 重启、重复消息。固定随机种子或可配置延迟，保证自动化测试可复现。

LuminaProvider 使用官方 CLI。通过 argv 列表执行，禁止 shell=True、未经验证的参数拼接、未经信任的路径/可执行文件。独立捕获 stdout/stderr，输出大小与执行时间有限制，清理进程及其子进程，记录脱敏错误。不把 Key、完整 prompt、源素材的签名 URL 等敏感数据写入日志或 tracing。使用账号隔离 Worker 或由管理员锁定单个账号配置。CLI/Skill 版本锁定，更新需重新运行契约测试。

## 5. Model Registry / API Schema

通过同步服务获取当前官方模型 ID、显示名称、版本、支持模式、动态参数 Schema、默认值、约束、模型能力、启用状态、最近同步时间。保留原始 schema 的受控版本快照与标准化 schema；每个任务保存对应版本和实际输入。仅在成功同步后原子切换当前版本；请求使用旧版本时给出明确兼容策略。多个账号的可用模型权限需按凭证和租户授权验证。

面向客户的模型别名与 Provider ID 分离。Facade 仅暴露经过实际验证的参数，将客户请求映射到实际 CLI 类型与输入，不直接透传任意字段。支持模型专属扩展字段白名单，未支持模式/参数明确返回 422。

## 6. REST API 与 SDK 使用体验

实现版本化、文档完整的 HTTP REST API（无需完全复制 ModelArk 的私有行为）。

建议端点：
- GET /health：存活
- GET /ready：依赖准备情况（不泄露秘密）
- GET /v1/models
- GET /v1/models/{model_id}
- POST /v1/assets
- GET /v1/assets/{asset_id}
- POST /v1/videos/generations：创建任务，202 Accepted
- GET /v1/videos/generations/{task_id}：任务查询
- GET /v1/videos/generations：支持分页/过滤
- GET /v1/usage
- 管理端 /admin/*：账号、API Key、模型、Provider、任务、审计、配置
- OpenAPI /docs（本地启用；部署时可限制访问）

对外创建请求示例（自建 API，并非已验证的 Lumina 参数）：
```json
{
  "model": "seedance-video-demo",
  "mode": "text-to-video",
  "prompt": "A cinematic view of the Dubai skyline at sunset",
  "duration": 5,
  "resolution": "720p",
  "aspect_ratio": "16:9",
  "reference_assets": [],
  "model_parameters": {}
}
```
仅示例字段。真实模式的模型名和参数必须根据发现结果注册；示例 demo 不出现在真实模型目录中。

返回示例：
```json
{
  "id": "vid_opaque_internal_id",
  "model": "seedance-video-demo",
  "status": "queued",
  "mode": "mock"
}
```
结果含：id、model、status、created_at、updated_at、completed_at、output（可用时的验证后下载地址）、error（结构化 code/message/retryable）、mock/live 标识。不要暴露上游账号或敏感原始响应。

实现 Bearer API Key、X-Request-ID/Correlation ID、Idempotency-Key、合理 HTTP 状态码、Retry-After、统一错误对象、最大请求大小、可配置 CORS 和分页。提供 curl / Python / JavaScript 示例以及可执行 smoke test。Webhook 是可选里程碑：如实现，终态事件签名、唯一 event_id、有限重试、幂等、SSRF 防护、交付状态可查询；若未实现，不能接受该字段后静默丢弃。

同一租户 + 相同 Idempotency-Key + 相同规范化请求返回同一内部任务；相同 Key 但不同请求返回 409。数据库唯一约束保证并发情况下不会创建重复记录。上游未提供可验证幂等能力时，不宣称端到端 exactly-once；遇不确定提交必须保守处理。

## 7. 持久化异步任务与可靠性

数据库状态机至少：
QUEUED → PREPARING → SUBMITTING → RUNNING → DOWNLOADING → SUCCEEDED。
另有 FAILED、SUBMISSION_UNKNOWN、DOWNLOAD_RETRY；只有上游明确支持并验证后才开放 CANCELLED/CANCEL API。内部状态、上游状态、对外状态分离。记录每次状态变化、原因和时间。

POST 创建任务与 outbox 记录同一 DB 事务；独立 dispatcher 可重放未发送 outbox。Worker 执行前检查状态、租户/模型授权、幂等标识、租约和数据库锁；重复 delivery 不重复提交。任务队列不是唯一事实来源。

拆分：
- Submit Worker：素材准备、校验、安全检查、上游提交、持久化 provider_task_id。
- Polling Worker：按 next_poll_at 查询同一个 ID，尊重上游速率，退避+抖动；不让长视频占用持续 CLI 进程。
- Asset Worker：下载原始合法结果 URL，保留必要查询参数，校验大小/MIME/可播放性，按授权保存文件，生成有期限的租户访问 URL。
- Recovery / Reconciler：恢复过期租约、未发送 outbox、已有上游 ID 的任务、可重试文件下载及过期凭证状态；提供人工核对入口。

非常重要：
- CLI 超时、Worker 崩溃或 stdout 损坏可能意味着上游已接受但本地未知。若不能证明未提交或没有官方可用的幂等/核对机制，进入 SUBMISSION_UNKNOWN，保持记录、禁止盲目重发；人工核对并记录决定。
- 已知上游 Task ID 的任务只查询原任务，不重新生成。
- 仅下载失败时重新下载，不重新生成。
- 失败需按稳定错误 code/category/retryable 分类；仅在明确安全可重试时有限重试。
- 认证错误、权限不足、配额错误、输入错误、内容政策拒绝不自动重试生成。
- 所有非终态设置恢复机制及有效的等待/过期策略。超时不应伪造上游失败。
- 结果文件不存在或下载未验证时不标记本地交付成功。不得伪造任务取消。
- 若上游不支持主动取消，客户端只能停止本地等待或仅取消尚未提交的本地任务，界面明确说明。

## 8. 媒体与网络安全

支持用户拥有权利的文本、图片，以及经已验证模型启用的视频/音频参考。
- 文件大小、真实 MIME、媒体格式、扩展名、尺寸/时长限制，根据模型 Schema 校验。
- 临时文件隔离目录、随机文件名、防路径遍历、磁盘空间预算及定期清理。
- 对远程 URL 输入默认仅接受 HTTPS，通过严格 URL/重定向检查、DNS/IP 验证及网络 egress 约束防 SSRF（拒绝 loopback、内网、链路本地、云 metadata 等），每次重定向复核；限制最大字节数、超时及跳转次数。开发测试可使用专门白名单 fixture 地址，禁止默认放开内网。
- 对 CLI 传参的 Store ID、模型和模式执行白名单验证。文件暂存与账号/租户隔离，保存映射。
- 输出文件保留原始来源及必要标记；不去除水印。不把上游签名 URL 作为长期访问凭证，合法转存后发放自有短期签名 URL；若授权不允许转存，使用经授权的结果交付机制并说明有效期。
- 所有素材与结果以 tenant_id 关联，严格访问控制、清理和留存策略。
- 内容安全拒绝正常传播，不改写请求绕过审核；记录必要的审计元数据、避免存储敏感内容。

## 9. 数据库设计与管理权限

Alembic migration 真实创建：
- tenants, users, api_keys
- providers, provider_credentials（只存 Secret 引用）
- models, model_schema_versions
- generation_tasks, task_events, outbox_events
- media_assets, usage_records
- webhook_deliveries（若启用）
- audit_logs

generation_tasks 字段至少包含：id、tenant_id、api_key_id、provider_id、credential_ref、provider_task_id、model_id、model_schema_version、request_payload（最小化敏感内容）、request_hash、idempotency_key、status、provider_status、result_object_key、error_code、error_message、created_at、submitted_at、completed_at、next_poll_at、retry_count、version/lease。

建必要主键、外键、索引、租户级唯一约束与并发保护；轮询使用 next_poll_at/status 索引，查询分页合理。数据库备份/恢复与迁移回退策略写入文档，不擅自清空已有 DB。

身份体系：
- Admin 及普通用户的会话认证，密码用成熟的安全哈希与安全 cookie/CSRF 防护；管理员从安全初始化流程创建，不内置公开默认密码；本机绑定也不能跳过认证。
- Customer API Key 由自建系统签发，完整值仅首次创建时展示，存储安全验证值及可识别前缀，支持撤销、过期、模型权限、调用统计。
- Provider Credential 与客户 Key 分离；不得向下游显示上游 Key、账号活动目录或内部错误堆栈。
- 任务、列表、资产、用量、API Key 和 Webhook 全链路 tenant_id 隔离，不能依赖前端过滤；管理员查看跨租户数据需明确 RBAC 与审计。

## 10. 并发、调度、限流、用量

区分请求 RPS/RPM、CLI 进程并发、上游提交速率、已提交且活跃任务并发、查询速率、文件下载并发。

实现可配置全局、Provider、租户、API Key 预算；用有原子性的 Redis 计数/令牌桶/lease 与数据库状态恢复避免超发。初始 mock 和真实配置分开。真实额度来自授权/实测，不宣称无限 SLA。使用有界队列、租户公平调度，超限返回明确 429 或排队状态，尊重 retry_after，查询退避与抖动。

统计每个 API Key 的请求、任务、完成/失败、耗时、生成规格和实际可得用量；可选记录上游明确返回的估算/用量字段，估算与实际分开，不虚构账单、不做价格/支付系统。对于高消耗任务需在 UI 明确为 live，由操作人选定并确认。

## 11. 前端控制台（实际连接后端）

构建原创、精致、专业的 AI Infrastructure Console，默认英文界面，提供简体中文切换（至少核心导航和主要状态；未完成部分说明）。适配桌面/移动端，Light/Dark Mode，使用可访问的控件、清楚的空态/错误态/loading、真实数据或明确标记的 demo 数据。不要复制现有专有产品界面。禁止纯静态 UI 或无效按钮。

左侧导航：
- Overview
- Playground
- Models
- Tasks
- API Keys
- Providers
- Usage
- Logs
- Settings
- API Documentation

**Overview**：请求、队列、活跃任务、成功/失败、成功率、生成耗时、Provider Health、近期任务列表；mock/live 区分。
**Playground**：按实际模型能力动态生成参数表单；选择模式、输入 prompt、参考图上传、分辨率/比例/时长等有效选项；请求预览、Generate、实时任务状态、任务详情、视频预览/下载、历史；调用真实 API 不直接访问上游，不暴露凭证。真实消耗前明确确认或使用已获确认的调用范围。
**Models**：实际模型列表、版本、模式、Schema、最近同步、启停和验证错误。
**Tasks**：分页、筛选、搜索、状态时间线、错误、输出、下载。只有实际支持的操作才有按钮；重试下载与重新生成区别明显。
**API Keys**：创建、仅首次展示、权限、撤销、最近使用、限流；不回显旧 Key。
**Providers**：CLI 版本、认证健康状态、配置、容量、能力、同步结果，mock/live 可见。只允许管理员进行凭证初始化/引用绑定；不在浏览器中向上游发送 Key。
**Usage / Logs**：真实统计及筛选，敏感字段脱敏，相关 Task / Request ID 可追踪。
**Settings**：限流、数据保留、存储、账户等实际可配置功能。
**API Documentation**：Authentication、Models、Create / Query Video、Assets、Error Codes、可复制实际可运行 curl/Python/JS 示例；与 OpenAPI 一致。

核心页面和核心按钮必须真实可用，浏览器验收至少覆盖桌面/移动、表单、创建任务、轮询、结果展示、失败态、API Key 创建和任务归属访问控制。

## 12. Observability 与运行安全

记录结构化 log：request_id、tenant_id（不暴露 PII）、task_id、provider、state transition、upstream_log_id（若提供）、latency、error_code。不要记录密钥、完整命令、用户私有素材 URL 或敏感输入。
指标：API RPS、API P50/P95/P99、队列长度、等待、提交时延、生成时延、端到端时延、任务成功率、活跃上游任务、轮询 QPS、CLI 进程数、限流/下载失败、provider health。
配置健康检查和 readiness；区分 API 存活、数据库/队列准备、上游不可用。依赖不可用时给明确状态，不伪造 Provider Healthy。日志轮转、任务数据留存、告警阈值配置。限制资源消耗、请求大小、批次和并发。

## 13. 本地和容器部署交付物

提供：
- .env.example（没有真实密钥，包含合理安全默认值、mock 模式、localhost、数据库/队列等）
- .gitignore（排除 .env、凭证、日志、上传视频、数据库、依赖和构建产物）
- docker-compose.infra.yml（本机 PG/Redis，MinIO 可选）
- docker-compose.yml（Linux 容器环境完整栈，明确 mock/lumina profile）
- Dockerfile（分离构建/运行、非 root、版本锁定、secret 不进 image）
- scripts/check-env.sh
- scripts/bootstrap.sh
- scripts/dev-up.sh
- scripts/dev-down.sh
- scripts/smoke-test.sh
- Makefile（make doctor / setup / dev / test / smoke / down 等，名称可以调整，但文档与实际一致）
- README.md 逐条指导从空 Mac 安装依赖，到首次登录、访问 localhost、模拟/真实切换、备份、停止、更新、排错、未来 Linux 部署。

本机开发建议明确端口，例如 Frontend 3000、Backend 8000、Compose PG/Redis 各自限制在 loopback；实际端口由配置决定，不公开监听。

首次启动：初始化数据库 → 执行 migration → 管理员通过安全方式创建 → 启动 API / Worker / Scheduler / Frontend → health/ready → smoke test。
停止操作只停止该项目进程及容器，不默认删除数据卷；删除数据需用户明确授权。

## 14. Tests / Acceptance / Evidence

必须实际执行并保存输出摘要：
- 单元测试：schema validation、model mapping、CLI parsing、error normalization、auth、idempotency、state transitions、URL validation。
- 集成测试：Postgres migration、outbox、队列、重复 delivery、多 Worker 并发、任务恢复、租户隔离、限流、素材 upload/download、安全签名 URL、无效 Key、查询/提交超时、异常响应。
- E2E：用户登录 → 创建 Key → Playground 创建 mock T2V → 排队/运行 → 成功并可播放/下载 → 用量和日志同步 → 使用 curl 创建/查询；I2V 至少验证素材处理链路。
- 故障测试：Worker 重启、队列短暂不可用、提交状态未知、下载失败、上游不可用、不重发真实生成；对每项给已实测结果。
- 前端：typecheck、lint、build、浏览器实际检查各核心页面交互、长文本、窄屏、错误与空态。
- Security regression：非租户访问、无效/撤销 Key、SSRF、路径遍历、命令输入、日志脱敏、凭证未入 Git、公开端口检查。

真实联调单独执行：
A. 安装及认证验证（非付费操作，用户按需要授权）。
B. 获取模型、Schema 及映射，记录实际模型能力。
C. 在用户确认真实任务参数、次数和资源消耗之后，提交 1 个 T2V 测试；持久化 ID 并查询，下载和验证生成结果。
D. 经确认后提交 1 个 I2V 测试，使用有权使用的素材。
E. 通过自建 API 和 Playground 联调真实 Provider；尽量复用已获得授权的测试任务，不为展示重复消耗资源。任何扩大测试次数、配额/并发测试应再次确认授权范围。
F. 测试受授权的低负载并发，记录环境、请求数、延迟、失败和上游限制；不能把理论数字作为基准实测。

如果没有凭证、授权、额度、网络或安全安装条件，先完成 Mock 模式及其他可独立测试项，明确 live pending。报告 MUST 区分 PASSED, FAILED, NOT RUN, BLOCKED。禁止根据代码存在推断测试通过，不编造数据。

## 15. 里程碑与执行顺序

### Phase 0 — Inspection & design
检查已有项目/本机、官方 CLI 资料、架构、可用能力与阻塞。写 docs/ARCHITECTURE.md、docs/IMPLEMENTATION_PLAN.md、docs/CLI_CAPABILITY_MATRIX.md、docs/DECISIONS.md。然后继续，不只交付计划。

### Phase 1 — Local foundation
初始化仓库、目录、依赖、infra compose、DB migration、backend health、frontend shell、脚本和 MockProvider。真实验证基础启动。

### Phase 2 — Core Gateway
Provider interface、模型注册、API Key 与租户、HTTP API、媒体接口、异步持久化状态机、outbox、队列、Worker、结果交付、基础日志和用量。先打通 mock API 闭环。

### Phase 3 — Lumina CLI Adapter
按官方文档安装/检查，安全 runner、认证健康、动态模型 Schema、输入映射、素材 Store ID、异步提交、状态解析、结果交付。缺真实账号时以 fixture 测试，不要阻塞其他工作。

### Phase 4 — Console
实现动态 Playground、Models/Tasks、Provider、API Keys、Usage/Logs、Settings、Docs；与真实 API 连接并进行浏览器测试。

### Phase 5 — Reliability / Security
限流、恢复、故障测试、租户安全、密钥、网络防护、指标、前端响应式，修复发现的问题。

### Phase 6 — Run & verify
完成 Mac 本地运行和 smoke/E2E，用户授权后真实 T2V/I2V 联调。完善 Linux Compose 迁移方案，对未实际验证的部分说明限制。禁止未经授权发布到公网或 GitHub。

### Phase 7 — Delivery
整理运行指令、操作截图（不含密钥/私有素材）、测试说明、验收矩阵、已知限制、未来扩展计划。确保从空仓库/新本机按 README 可复现。输出当前项目路径、服务实际访问地址、版本、关键启动/停止命令、测试结果、待用户完成项。

每阶段更新 docs/PROGRESS.md，不重复已成功的不可逆操作；遇到真正缺失的输入时先推进不依赖该输入的阶段。

## 16. Definition of Done（最终验收）

以下至少全部达到，才称为 **Local MVP Complete**：
- [ ] macOS 项目可由文档中的单一启动流程运行（或清晰的少量命令），停止不影响其他项目。
- [ ] PostgreSQL/Redis 与 migration 通过。
- [ ] 管理员登录、客户 API Key 创建/撤销、租户权限测试通过。
- [ ] GET models、POST 生成、GET 查询、文件交付和用量 API 可用。
- [ ] MockProvider T2V/I2V 端到端闭环真实跑通，数据明确标记 mock。
- [ ] 管理控制台主要页面可使用、Playground 能触发 API 并显示状态及结果。
- [ ] LuminaProvider 代码和已知官方 CLI 契约测试通过（未认证时标记 live pending）。
- [ ] 遇超时/重启/重复提交不会无条件重复生成；状态未知需人工核对。
- [ ] 无明文密钥入库/日志/Git，租户隔离/安全测试通过。
- [ ] 核心自动化构建和测试通过，测试结果已记录。
- [ ] README / OpenAPI / 部署和排错文档完整。

另设 **Live Integration Verified** 验收：
- [ ] 真实 Lumina 认证与动态模型权限经过验证。
- [ ] 用户批准的真实 Seedance T2V/I2V 任务由自建 API 创建、查询至终态并交付可用结果（使用权及留存方式合规）。
- [ ] 实测真实任务状态/错误/用量字段适配，记录实际观察到的延迟和上游限制。
- [ ] 不将任何 Mock 或未运行测试标记为真实通过。

**Production Ready 不在此次自动验收范围内。** 未来需确认外部 API 分发授权、生产配额、SLA、安全评审、存储合规、监控、备份与负载测试，再部署及开放公网。

## 17. Required documentation

持续创建/维护：
- README.md（新手可在 Mac 直接执行）
- AGENTS.md
- docs/ARCHITECTURE.md
- docs/CLI_CAPABILITY_MATRIX.md
- docs/IMPLEMENTATION_PLAN.md
- docs/PROGRESS.md
- docs/DECISIONS.md
- docs/API_CONTRACT.md
- docs/LOCAL_SETUP.md
- docs/SECURITY.md
- docs/DEPLOYMENT.md
- docs/TEST_REPORT.md
- docs/KNOWN_LIMITATIONS.md

每项未实现/未确认的功能都记录：当前状态、原因、影响、下一步。给出开发与运行命令时验证确实存在。最终交付不包含凭证、不包含未经授权的真实视频。不要为了文档把不存在的功能描述为完成。

## 18. 现在开始

请立即在当前本地仓库执行 Phase 0。检查现状、读取官方资料，然后持续执行 Phase 1–7，实际生成并运行软件，测试和修复，不要只给我一个 Plan。

若需要我执行人工步骤（例如启动 Docker Desktop，打开 Lumina 授权页或批准真实生成），明确列出具体操作、所需时间及原因；先完成所有不依赖该步骤的工作。不要在没有确认的情况下访问任何付费生成资源。

最终给我一个在 Mac 上可以直接打开、使用、测试并继续开发的 Lumina API Gateway，以及易于迁移到 Linux 的项目代码和部署说明。
