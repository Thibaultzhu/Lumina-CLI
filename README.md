# Lumina API Gateway

**简体中文** · [English](README.en.md)

[部署提示词](docs/DEPLOYMENT_PROMPT.md) · [Deployment prompts](docs/en/DEPLOYMENT_PROMPT.md) · [开发主提示词](Lumina_API_Gateway_Codex_Master_Prompt.md) · [Development prompt](Lumina_API_Gateway_Codex_Master_Prompt.en.md)

通过一套 REST API 和网页控制台接入视频、图片、音频模型。每位用户绑定自己的 Lumina 账号，给应用签发独立的 Gateway API Key。网关负责权限、用量、异步任务和结果交付。

## 系统架构

```mermaid
flowchart TB
    UI["React 控制台与 Playground<br/>Nginx 或 Vite · 会话 + CSRF"] --> API
    App["客户应用<br/>Gateway API Key"] --> API
    API["FastAPI 网关 · 工作区隔离<br/>授权 · 参数校验 · 预算"]
    API <--> DB[("PostgreSQL<br/>模型快照 · 任务 · 用量")]
    API <--> C[("Redis<br/>会话 · 限流 · 报价")]
    DB --> D["Dispatch · 同步与调度"]
    D --> R["Redis 队列 · 任务 ID 与版本"]
    R --> S["Submit<br/>复核与提交"]
    R --> P["Poll<br/>查询进度"]
    R --> A["Asset<br/>下载与校验"]
    S --> Provider["Provider · 按实例选择"]
    P --> Provider
    Provider --> Mock["MockProvider<br/>本地模拟媒体"]
    Provider --> Live["LuminaProvider<br/>隔离 CLI → 官方平台"]
    A --> Files[("私有文件存储")]
    Files --> Download["5 分钟签名下载"]
    classDef api fill:#e6f0ff,stroke:#4278b9,color:#173c70
    classDef worker fill:#e2f5ed,stroke:#39846a,color:#164f42
    classDef storage fill:#fff2dc,stroke:#b78436,color:#61420f
    class UI,App,API api
    class D,S,P,A worker
    class DB,C,R,Files storage
```

图中两处 Redis 表示同一实例的不同用途。Worker 将状态写回 PostgreSQL，再由 Dispatch 分发下一步。一个实例只使用一个 Provider。公网或分域部署可在 Web 和 API 前使用 Caddy 或已有 HTTPS 反向代理。

| 想了解什么 | 从哪里开始 |
|---|---|
| 组件职责、数据保存位置、部署边界 | [系统设计](docs/ARCHITECTURE.md) |
| 账号绑定后，模型、表单和文档如何同步 | [模型同步](docs/ARCHITECTURE.md#sync) |
| 什么操作只校验，什么操作会提交 | [参数校验与授权](docs/ARCHITECTURE.md#validate) |
| 生成、重试、扣账和下载如何衔接 | [异步生成与交付](docs/ARCHITECTURE.md#delivery) |
| 每个 HTTP 接口需要什么身份、会读写什么 | [完整接口索引](docs/ROUTES.md) · [请求与响应约定](docs/API_CONTRACT.md) |

## 界面语言

登录页与控制台顶部可选择「自动」「简体中文」或「English」。自动模式按浏览器偏好顺序选择中文或英文，均不匹配时使用英文。安装向导默认跟随系统语言。在任意输入提示处单独输入 `/zh`、`/en` 或 `/auto` 并回车，可切换语言并重新显示当前问题。

## 首次安装

在项目根目录执行 `make install`，按提示启动独立 Docker 实例，无需编辑 .env。默认仅在本机运行 Mock。已有向导实例输入同一后缀即可重跑。

- [系统使用手册](docs/USER_MANUAL.md) 涵盖登录、连接、Playground、密钥、无消耗练习和管理员权限。
- [独立部署手册](docs/DEPLOYMENT.md) 说明环境、五种入口、证书、备份及恢复。
- [部署提示词](docs/DEPLOYMENT_PROMPT.md) 提供可复制给 AI 助手的安装及排障指令。

下方固定回环链接用于 Mac 开发环境，向导部署请以安装输出为准。

## 部署与同步 · 0.5

在全新目录运行 `make stack` 即可启动独立 Docker Mock 实例。终端会打印回环地址与首次管理员密码文件位置。[部署指南](docs/DEPLOYMENT.md) 包含 SaaS、私有部署、反向代理、升级和备份。默认不开公网端口。

管理员在 Settings 选择可信 API Base URL，调整 60 秒至 7 天的同步周期。模型文档、Swagger、调用示例与任务签名链接跟随当前地址。命令行示例通过 LUMINA_API_BASE 指定入口。查看 [API 约定](docs/API_CONTRACT.md)。

## 写入与权限 · 0.4

[Live 管理员控制台](http://127.0.0.1:13001/control) 支持在线开关、用户和渠道授权、模型白名单、密钥权限及有效期、日月额度和并发。开关由数据库持久化。详见[操作和升级说明](docs/WRITE_CONTROL.md)。

## 个人工作区 · 0.3

在 [Live 登录页](http://127.0.0.1:13001/) 选择「创建个人账号」。注册后自动打开 [Lumina 账号](http://127.0.0.1:13001/connection)。每位客户应注册独立账号，避免共享管理员账号。

1. 在运行网关的 Mac 上点击「一键连接 Lumina」，在官方浏览器页面核对并授权自己的账号。密钥由官方提供，平台不能静默代签。
2. 也可在输入框上方点击「获取 Lumina API Key」，在官方页面登录、创建或复制 Key。回到网关粘贴至密码框，点击「验证并绑定」。
3. 等待个人模型目录、身份及可用额度同步完成。切换到 [API Keys](http://127.0.0.1:13001/keys)，点击 Create key，填写名称、限流和有效期，勾选模型，点击 Issue key。应用只需使用本页一次性展示的 lg_ 密钥。
4. 访问 [Playground](http://127.0.0.1:13001/playground) 本地校验。Live 写入状态见管理员控制台，绑定不发起生成。解绑会清空本地个人连接并撤销该工作区的网关密钥。若要撤销官方 Key，请在官方页面另行操作。

本机开发栈默认不对外开放。分发源码时务必排除 .env、.local、数据卷、密钥和备份。新机器需要自行安装官方 CLI，可以不预先授权管理员账号。远程环境使用手动绑定，部署前阅读 [安全边界](docs/SECURITY.md)。

在 Mac 上运行视频、图片、音频异步网关。默认使用 MockProvider。Live 通过官方 CLI 定期同步，默认只读。当前账号 45 个目录条目，见[覆盖矩阵](docs/MODEL_COVERAGE.md)和[动态 API](docs/API_CONTRACT.md)。历史仅 Seedance 2.0 Mini 两条视频经过真实生成验收。

| 本机入口 | Mock | Live |
|---|---|---|
| 控制台 | [3000](http://127.0.0.1:3000/) | [13001](http://127.0.0.1:13001/) |
| OpenAPI | [8000/docs](http://127.0.0.1:8000/docs) | [18001/docs](http://127.0.0.1:18001/docs) |
| 就绪探针 | [8000/ready](http://127.0.0.1:8000/ready) | [18001/ready](http://127.0.0.1:18001/ready) |

## 首次运行

已有此工作区可直接从第 3 步登录。换一台 Mac 时，先按 [环境配置](docs/LOCAL_SETUP.md) 安装 Git、uv、Node 22、ffmpeg、Docker Desktop 并启动 Docker。无需 GitHub、GPU 或 Lumina 账号即可完成 Mock 测试。

1. 在终端进入项目目录。当前 Mac 可运行 `cd "$HOME/Desktop/Lumina CLI"`。运行 `make doctor` 核对工具、端口和网络。
2. 执行 `make setup && make dev`。首次创建 .env、Python 3.12 虚拟环境、npm 依赖、私有测试片、数据库、迁移和管理账号。等待两个 200。端口冲突时以启动输出为准。
3. 管理员用户名为 `admin`。本机 Mock 与 Live 分别使用各自的随机密码。升级后原开发密码覆盖不再生效。仅在本机终端复制对应密码，用完清空剪贴板。

```bash
pbcopy < .local/admin-mock
# 仅 Live 控制台
pbcopy < .local/admin-lumina
```

4. 在 Playground 输入提示词，点击 Generate。选择 Image-to-video 后上传有权使用的 PNG 或 JPEG。Mock 按类型返回固定 MP4、合成 PNG 或 WAV。通过 History 和 Tasks 查看状态、时间线与结果。进入 API Keys 创建客户密钥，完整值只显示一次。
5. 运行 `make smoke` 用 curl 创建和查询 Mock 任务，下载并用 FFmpeg 解码，最后撤销临时密钥。执行 `make test` 测试隔离数据库、队列和前端，执行 `make e2e` 在 Chrome 中操作本机 Mock 控制台。E2E 会留下带 Mock 标记的记录。

![Mock 控制台](docs/screenshots/overview.png)

## Live 联调

本机已完成隔离安装与登录。后续运行 `make live` 即可启动独立 Live 栈，查看已完成任务不会创建新任务。新机器在安装依赖后运行 `make cli` 和 `make live`。如需本机默认 CLI 账号，可在启动前执行 `make auth`。在 BytePlus 官方页面完成登录。若稳定发行已变化，先按 [CLI 能力记录](docs/CLI_CAPABILITY_MATRIX.md) 审阅更新，安装器会拒绝未经核对的版本。

进入 [Live Playground](http://127.0.0.1:13001/playground) 选择模型和模式，使用本地校验。进入 [API Documentation](http://127.0.0.1:13001/docs) 复制当前版本示例。Models 支持手动刷新。默认关闭上传、估算与提交。仅在另行获准后，由平台管理员在「写入与权限」开启写入，无需重启。素材暂存前会询问。点击 Estimate & review 获取最新估算与可用额度。只有明确同意一次具体消耗才可提交。确认后 Worker 再核对凭证与估算。禁止重复点击来处理超时，先检查 Tasks 与 Logs。未授权的公共分发、真实压测和追加生成均未启用为自动测试。

## 运维

| 操作 | 执行 |
|---|---|
| 启动 Mock 和 Live | `make dev` 和 `make live` |
| 停止指定环境 | `make down` 或 `make live-down` |
| 停止两套服务 | `make live-down && make down`，保留数据库卷 |
| 备份 | `scripts/backup.sh` 或 `LIVE=1 scripts/backup.sh` |
| 查看日志 | `tail -f .local/mock/api.log`，Live 为 .local/lumina/ |
| 重新安装锁定依赖 | 停止两套服务、备份后执行 `make setup && make dev` |
| 接口示例 | [curl、Python、JavaScript 和错误处理](docs/API_CONTRACT.md) |

更多细节见 [启动与排错](docs/LOCAL_SETUP.md)、[设计](docs/ARCHITECTURE.md)、[安全](docs/SECURITY.md)、[备份恢复与 Linux](docs/DEPLOYMENT.md)、[测试报告](docs/TEST_REPORT.md)、[限制](docs/KNOWN_LIMITATIONS.md) 和 [进度](docs/PROGRESS.md)。
