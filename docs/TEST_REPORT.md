# 验收记录 · 2026-12-23

环境为 macOS 15.6.1 arm64，16 GiB RAM，虚拟环境 CPython 3.12.11，Node 22.23.1，npm 10.9.8，uv 0.11.16，Docker Desktop Engine 28.5.2 / Compose 2.40.3，PostgreSQL 16、Redis 7，FFmpeg 8.1.1，官方 Lumina CLI / Skill 1.0.3。以最后一次完整回归及下列专项测试为依据。历史失败及修复单列。原始本机日志在 .local 下，未纳入 Git。

## 0.2 动态多模型回归 · 2026-12-23

| 状态 | 环境与方法 | 范围 |
|---|---|---|
| PASSED | 官方 CLI 1.0.3 只读 | 45 个目录条目均已读取 detail 和动态 Skill。Seed Speech 35 个音色及语言匹配。管理接口触发实际刷新，状态由 running 到 ready。 |
| PASSED | 本地快照与合成素材元数据 | 43 个视频标准分支、3 个草稿与 3 个定稿分支、26 个图片分支、2 个音频分支。定稿占位符只验证本地合同，独立 fixture 检查父任务、过期、模式和定稿许可。详见[逐项结果](MODEL_COVERAGE.md)。 |
| PASSED | Live 网关本地 HTTP | 45 份模型 OpenAPI 的版本与分支一致。32 个无需上传或父任务的示例通过本地 validate。未调用 Lumina 生成。 |
| PASSED | make test | 隔离 PostgreSQL 和 Redis，55 个 pytest 通过。含图片多结果、音频交付、签名索引、跨模型访问、同步回滚与只读保护。TypeScript、ESLint、Vite 构建通过。Starlette TestClient 依赖弃用提示及构建器忽略第三方 use client 指令的警告仍存在。 |
| PASSED | Mock smoke 与 Chrome | Mock 视频完整下载解码，Mock 图片和音频任务可在浏览器预览。READ_LIVE=1 make e2e 共 6 项通过。首次 Live 表单测试选中 ev 导致缺少素材，修复默认模式后复测通过。 |
| PASSED | 历史 Live 文件 | 两条 Seedance 2.0 Mini 历史视频重新下载比对与解码通过，数据库仍仅 2 条 SUCCEEDED 视频。 |
| BLOCKED | Seed Audio 1.0 Beta | 官方按秒估算，无法确认总额，禁用实时报价与提交。Seedance 1.0 Fast 早期估算不可用，本轮未复测。 |
| NOT RUN | 本轮上游写操作 | 零上传、零真实生成、零新生成费用。没有验证其他模型的实际计费、任务响应或结果域名。未等待完整 6 小时定时周期。 |

复测快照可执行 `LIVE=1 bash -c 'source scripts/common.sh; python scripts/catalog-report.py'`。该脚本仅读取本地数据库并更新覆盖矩阵。以下为上一版历史记录。

## Mac Local MVP

| 状态 | 检查 | 实测结果与证据 |
|---|---|---|
| PASSED | make doctor | 官方入口、发行 VERSION、PyPI 和 npm 均返回 200。实测本项目监听仅 127.0.0.1，未干扰已有 5432、6379、8001。 |
| PASSED | make setup / dev / live | npm ci、uv pip sync、Alembic 001、管理员初始化、工作进程与前端成功。两组 ready HTTP 200，PG、Redis、dispatch、submit、poll、asset 全部响应。 |
| PASSED | 停止与恢复 | 先停 Live，Mock 仍 ready。再停 Mock，本项目六个端口释放。重新 setup、dev、smoke、live，真实任务和文件仍可访问。.local/restart.log。 |
| PASSED | make test | 最终 43 passed，20.20 秒，1 项 Starlette TestClient 对 httpx 的弃用警告。.local/test-final.log。真实 PG / Redis 独立项目 lumina-spec，不接 Lumina 上游。 |
| PASSED | 前端和代码检查 | TypeScript、ESLint、Vite build、ruff check backend。拆包后 React 222.26 kB、chart 426.20 kB、入口 128.46 kB。构建忽略依赖的 use client 指令，npm ci 报 ESLint 9 弃用警告。 |
| PASSED | make smoke | 登录、发放客户 Key、curl 查询模型、202 创建、轮询、签名文件 HTTP 下载、完整 FFmpeg 解码和撤销。固定测试片 282059 字节。 |
| PASSED | READ_LIVE=1 make e2e | 本机 Chrome 4 passed，18.7 秒。.local/e2e-final.log。普通 make e2e 默认跳过 Live 回放。 |
| PASSED | 备份与恢复 | 两个库 pg_dump + pg_restore --list；将 Mock 备份恢复到新库 lumina_restore_160519，001，8 个任务。原库未被覆盖。 |
| PASSED | 签名、访问与日志 | 撤销、伪造 Key、错误 CSRF / Origin、超限、跨租户、过期或篡改的签名、Range 206、下载附件头、路径穿越、内网 DNS、命令型 ID、私有输入隐藏。scripts/verify-private.py 检查 Git 可见文件和项目日志中的本机密码、Key 模式、签名参数与测试提示词。仅为规则扫描。 |

### MockProvider 和 CLI fixture 专项

- PASSED。隔离库迁移、outbox、同键 6 请求并发收敛为一个内部 ID，不同输入 409。5 个并发消费者竞争同一消息，只进入一次 SUBMITTING。真实测试进程提交中异常退出，租约过期后转 SUBMISSION_UNKNOWN，重复 delivery 不重发。领取前撤销密钥使任务拒绝提交。
- PASSED。停止测试 Redis 后依赖不可用，PG 事件仍存在，恢复 Redis 后继续派送。轮询 Worker 已轮询一次后终止，重启后继续同一 ID。故障注入覆盖排队、运行、上游失败、拒绝、限流、无效凭证、素材失败、超时、损坏 JSON、非零返回、下载一次失败和持续失败。人工重试下载保留 ID。异常场景均使用 Mock 或子进程 fixture。
- PASSED。CLI fixture 验证 stderr 分离、业务码、输出大小、超时、认证错误、根 video、envelope、拒绝草稿、多媒体 Store ID、估算与提交输入一致、额度不足及未知额度。上述注入不代表真实平台的错误与重试行为。
- PASSED。浏览器使用控制台真实后端登录、创建并撤销 Key、Mock T2V / I2V、播放与下载、失败态、搜索、时间线、用量、日志、模型、提供方、配置和文档，检查语言切换。390×844 窄屏、深色、1200 字符和空态。另建隔离普通成员，跨租户任务 404、管理接口 403，测试后停用该租户。
- PASSED。运行 `bash -c 'source scripts/common.sh; python scripts/mock-load.py'`，6 个并发本地 HTTP 任务，6 成功、0 失败，均只有一个提交事件。受理耗时中位 0.125 秒，最大 0.141 秒，结束耗时中位 3.394 秒，最大 5.291 秒。完成时间包含 450ms 客户端轮询。仅代表本机测试片，不能外推上游吞吐。

## Live Integration · 已授权的两次真实生成

A、B PASSED。通过受管 CLI 的浏览器回调完成本机与远端身份交叉核对，取实时视频目录、detail 与动态文档。准确映射见 [CLI 记录](CLI_CAPABILITY_MATRIX.md)。项目内 .local/cli 隔离 HOME，未读取其他活动账号。

C、D PASSED。用户分别批准 1 个文生视频、暂存项目纸船 PNG、1 个单图参考视频。两次都经真实网关 /admin/estimate、单次确认和 /v1/videos/generations；使用 Seedance 2.0 Mini，480p、16:9、97 帧、随机种子、音频开启。实际文件为 864×496，H.264 视频流 4.041667 秒、AAC 音频 4.096 秒。无第三次提交。

| 真实任务 | 估算 | 创建至取得上游 ID | 识别的查询响应次数 | 本地交付耗时 | 状态 |
|---|---:|---:|---:|---:|---|
| T2V | 5 | 5.70 s | 9 | 114.87 s | PASSED |
| 单图参考 I2V | 5 | 5.76 s | 10 | 112.28 s | PASSED |

首次文生视频取回根 video 时本机耗时 90.87 秒，因初始空白名单进入 DOWNLOAD_FAILED。确认官方结果域名后只重试下载。端到端 114.87 秒含人工处理。每个任务各有一个提交事件和独立的持久化上游 ID。观察到 queue、running、根 video、log_id。估算和实际扣费分别记录，逐任务实际用量未核实。

E PASSED（已有任务回放）。通过自建 API 创建，两条任务均在 Live Playground 历史中打开并播放。经签名 URL 下载的字节与落盘文件一致，ffmpeg -xerror 完整解码。只读复核命令为 `LIVE=1 bash -c 'source scripts/common.sh; python scripts/check-delivery.py'`，依赖本机私有任务指针和留存文件。没有在浏览器重新生成。

F NOT RUN。只批准了两次串行生成，未扩展到真实并发、配额压力、真实凭证过期或内容拒绝测试。不能证明上游 SLA 或幂等性。

## 故障与边界

- FAILED 后修复。带空格目录引起 Alembic import 失败，已设置 path_separator。8001 被占用，已调整 Live 端口和预检。Playwright 初测选择框精确标签超时、失败提示匹配两次，已补 aria-label 和精确定位，重跑通过。
- BLOCKED。Seedance 1.0 Fast 的官方估算为 MCP_FEATURE_UNAVAILABLE，保持禁用，未触发生成。
- NOT RUN。跨架构、远端 ECS、Linux Live 授权、生产负载、告警接入与公网部署。

## Linux 容器补充验收

- PASSED。docker compose --profile mock config -q 与 STACK_MODE=lumina docker compose --profile lumina config -q。实际运行只覆盖 Docker Desktop 上的 Linux arm64 Mock。
- FAILED 后修复。首次构建卡在 Docker Desktop 凭证助手，改用项目私有 Docker 配置匿名拉取公开基础镜像。后续 pip 下载超时，改为 BuildKit 依赖缓存、120 秒超时与有限重试。未修改全局凭证设置。
- PASSED。项目 lumina-build 使用回环 28080 / 28081。构建 web 与 api-mock，同一后端镜像用于四种独立进程。实际检查镜像操作系统 linux、架构 arm64、运行用户 gateway。8 个容器启动后通过 Nginx 登录、取得模型、提交 Mock、查询、签名下载和完整 FFmpeg 解码。再次构建纳入最终 OpenAPI 响应类型，第二次也成功，样片均为 282059 字节。.local/build-final.log 为重建记录。测试容器已停止，保留数据卷。
- NOT RUN。Linux 的官方 CLI 镜像与 Live 认证/生成、Intel、远端部署。未将本机 CLI 凭证映射到容器。

## 结论

Local MVP Complete。Live Integration Verified 限本机 Seedance 2.0 Mini 单阶段文生与单图参考各一次。真实并发与生产验收不在本次通过范围。API 文档的 Python / JavaScript 示例在本机 Mock 实际执行通过，curl 由 smoke 覆盖。新模型、上游真实异常形态及新增计费范围需重新验证。

## 0.3 个人授权增量 · 2026-12-23

- PASSED 独立 PostgreSQL / Redis 的 make test，59 项通过。验证两个独立个人工作区、撤销、模型权限、跨工作区版本隔离、加密凭证读取及篡改拒绝、模拟授权指令和本机开发密码限制。TypeScript、ESLint、Vite 构建通过。
- PASSED READ_LIVE=1 make e2e，8 项通过。注册、模拟绑定、自助发 Key、解绑后原 Key 返回 401。修复首轮选择器未考虑 Active 状态文字的问题。Live 页面检查只覆盖登录及绑定入口，未点击真实授权。
- PASSED 本机 Mock 与 Live 新密码登录、原密码被拒、携带转发头的开发登录被拒。确认 Live 写入仍关闭。原账号临时独立 HOME 从空凭证开始，加密封装与恢复后身份一致，读取额度及视频 30、图片 13、音频 2 个目录条目，每类首个模型 detail 和 skill 编译成功，临时目录正常清除。历史 Live 任务仍为 2 条。
- NOT RUN 以第二个真实账号绑定、调用官方签发、真实上传与生成、公开部署。没有改写原 CLI 的活动凭证。

### 个人授权排队
- PASSED lumina-spec 60 项测试，包含模拟占用 30 秒不重复授权。Ruff 通过。
- FAILED Live 首次个人绑定遇到 CLI_BUSY，未发起生成。修复后等待重新授权。

### Live 个人授权复测 · 2026-12-23
- PASSED Live 个人账号浏览器重新授权，连接 ready。界面演示权限配置，使用相同的个人签发接口返回 201。独立 Bearer 请求查询模型和 OpenAPI 返回 200，仅可见 seedance-mini。x2v 自定义参数和 examples/catalog.py 校验均 valid=true、submitted=false，个人任务数 0。未提交生成、估算或上传。未验证真实生成及两个不同上游账号并发。

### Gateway 模型白名单只读复核 · 2026-12-23
- PASSED 在只读事务中用两份有效 Gateway Key 的权限记录分别运行 models 与 validate。每份覆盖 45 个模型、77 个模式。目录和单模型过滤各允许 2 个，拒绝 43 个。每份 74 个未授权模式均返回 MODEL_UNAVAILABLE。
- PASSED 最新配置放行视频、图片各一个，拒绝其余 29 视频、12 图片、2 音频。文生图校验通过，需素材的两个模式通过权限关后返回 ASSET_NOT_FOUND。另一配置仅允许两个视频模型，文生视频校验通过。
- NOT RUN 密钥原文 Bearer 鉴权、上游官方密钥策略、限流、估价、上传、生成。全程未提交 HTTP 请求或调用上游。

### Live 普通用户 Playground 费用预估
- PASSED 重启后就绪检查 HTTP 200。Seedance Mini x2v 纯文本 480p、97 帧、16:9，带音频。本地校验通过，个人工作区新增一次 live.estimate，浏览器确认框已取消。全站任务前后均为 2 条，未完成 0 条。
- NOT RUN 未核对弹窗具体金额，未上传、确认付费或生成。

### 模型参数和请求示例
- PASSED TypeScript、ESLint、Vite 构建、后端 Ruff。Chrome 专项测试 3 项通过，含模拟数据的输入类型、引号转义、缺失素材、模式切换、旧版视频与 375px 窄屏。构建仍有第三方 use client 警告。
- PASSED 将本机只读目录快照作为浏览器离线数据，遍历 45 个模型的 77 个模式，检查中文说明、必填和固定参数。77 份页面生成的 JSON（视频 49、图片 26、音频 2）通过 Generation、validate_inputs 与 mapped 离线校验。素材使用合成元数据，草稿任务使用占位符。
- NOT RUN 本轮未调用真实生成、估价、上传，也未核实真实草稿归属、审批与上游执行。离线快照测试由 SCHEMA_FIXTURE 指向本机规范化模型数组，默认跳过。

## 0.4 · 写入与权限 · 2026-12-23

| 结果 | 环境 | 证据 |
|---|---|---|
| PASSED | 隔离 lumina-spec | scripts/test.sh 共 67 项通过，1 条 Starlette 测试客户端弃用提示。覆盖禁用及恢复、旧报价失效、跨渠道重放、用户和 Key 权限交集、越权编辑拒绝、过期、5 个并发请求争用 2 个额度、幂等重放、月限额、单用户执行上限、关闭后在途任务完成、CLI 临执行检查。估价使用合成响应，CLI 写调用由测试替身拦截。 |
| PASSED | 失败复测 | 首轮非平台管理员修改全局模型返回 403。加入越权断言和独立平台管理员用例。重复运行的共享测试客户端触发注册 429，改用独立客户端，未修改线上限流。 |
| PASSED | 本机 Mock 与前端 | Chrome 专项 4 项通过，覆盖管理员页面初始无写操作、注册绑定和 Key 生命周期、Schema 表单、窄屏。TypeScript、ESLint、Vite、Ruff 通过。 |
| PASSED | Live 只读 | 数据库版本 004，API、管理页面和数据库均显示开关开启且版本 1。未切换 Live。旧任务 2 条成功，密钥和任务无缺失所有者。PostgreSQL、Redis 和 4 类 Worker 就绪。 |
| NOT RUN | Live | 未做上传、估算、生成、并发压测或官方账单核对。用户新 Key 未取得真实校验返回，不计入通过。 |

## 0.5 · 部署与同步回归

| 结果 | 范围 | 验证 |
|---|---|---|
| PASSED | 隔离 lumina-spec | scripts/test.sh 81 项通过，保留一条 Starlette TestClient 弃用提示。含 URL 语法、非法 Host 和 Origin、伪造转发头、管理员权限、版本冲突、关闭注册、全局和个人同步、失败快照保护与重试时钟、跨域名结果地址和失效签名。 |
| PASSED | Chrome | 4 项本机 Mock 与离线表单测试，另 1 项独立 Docker 跨端口测试。验证管理员登录、保存外部地址、API 文档、模型示例中 cURL、Python 和 Node.js 地址联动。未运行示例中的真实生成。 |
| PASSED | Docker Desktop arm64 Mock | 新项目、独立密码、空卷启动，8 个容器健康。双图片任务在镜像重建后可继续下载。实际 HTTP 经本机回环分别验证本机、内网 IPv4、HTTPS 域名带路径的输出地址。请求只在回环中转，未实际访问远端。个人工作区设置 60 秒周期后观察到自动同步时间更新。 |
| PASSED | 故障复测 | 备用域名一度让本机部署被误判为远程并拒绝启动，已区分实际前端源和备用地址。首次跨端口测试早于服务就绪，修复配置后等待健康检查通过，再执行浏览器测试。 |
| PASSED | 工具链及 Live 只读 | Ruff、TypeScript、ESLint、Vite、两种 Compose 配置与私密信息检查通过。Live /ready 返回 200，OpenAPI 0.5.0，保留原本机地址、开启状态、两条历史任务。 |
| NOT RUN | 外部服务 | 未发布公网，未实测真实域名 TLS、跨站第三方 Cookie、Linux Live CLI、真实写入或扣费。 |

## Docker 安装向导与三份手册

| 结果 | 实际范围 |
|---|---|
| PASSED | make test-install 共 11 项，含网卡选择、NAT 分类、检测失败手填、DNS 模拟错误及重试、真实回环端口冲突、配置覆盖保护、已有代理路径、生产配置渲染、模拟证书检查失败及重跑 |
| PASSED | bash scripts/test.sh 独立 lumina-spec 后端 81 项通过，Starlette 测试客户端产生 1 条 httpx 弃用警告。Ruff、Shell 语法通过 |
| PASSED | Mac Docker Desktop 两个新 Mock 项目。私有本机 HTTP 与开放注册的本机双域 HTTPS。Caddy 内部 CA，仅回环端口。Docker 健康、runtime.js、health、ready、Swagger 地址和 OpenAPI servers 均通过。同名复用前后实例配置、管理员文件和 CA 根证书一致 |
| PASSED | scripts/check-install.py 经 TLS 验证 CORS、Secure Cookie、临时 Key 范围、mock-image 动态文档、视频兼容参数校验、模拟入队与 MP4 签名读取，拒绝无签名读取并撤销临时 Key。首次对兼容 mock-video 请求动态文档得到 422，改用支持动态契约的图片模型后复测通过 |
| PASSED | 使用手册 Python 示例直接经本机 Mock HTTP 运行。仅允许图片的临时 Key 校验 valid=true、submitted=false，音频详情返回 404，随后撤销。README 与三份手册的相对链接和 Bash 代码块做静态检查 |
| PASSED | 部署手册备份流程在 HTTPS Mock 项目执行，检查数据库清单、实例、私有媒体与 Caddy 归档。在同一隔离 Postgres 新建空库并恢复，读到两条模拟任务。原实例同名重启通过 |
| NOT RUN | 真实内网监听、外部出口 IP 查询、公网 DNS/端口、正式 ACME 申请或续期、现网 Nginx 改动、跨机切换、Linux Live 和浏览器全套 E2E。本轮未发起官方上传、估算或生成 |

## 客户视角首轮记录

首次基线为私有 GitHub main 57cc29cbe4a0faaa08c1f2d24ea554a15939f0ed。Mac arm64、Docker Desktop Linux 容器、Engine 28.5.2、Compose 2.40.3、Python 3.9.6、Make 3.81、Git 2.50.1。使用宿主已有工具、GitHub 仓库读取权限和 Docker 镜像缓存。新目录、新项目名、新卷，无根 .env，未复制开发栈依赖、CLI、登录态或私有数据。没有做无缓存构建。

- PASSED 按提示词与部署手册运行 make install，选择 Mock、开放注册、本地双域 HTTPS。无需改配置。9 个容器，所有宿主映射在回环。首次构建等待期间提前运行 curl 返回 77，向导完成后用实例 CA 和 --resolve 得到六项 ready。未修改系统解析和信任。
- BLOCKED 首次文档路径只提供 curl 检查，默认浏览器无法直接使用测试域名与内部 CA。Python 检查依赖初始不存在的 .venv。部署专用克隆运行隐私检查时缺根 .env。均保留为首次交付缺口。
- PASSED 修复后另装前端依赖和 Python 测试依赖，未复用开发项目。Chrome 各会话独立。管理员登录、普通用户注册、模拟绑定、重新登录、拒绝访问管理员控制、个人签发图片 Key、三种校验示例地址和模型 OpenAPI 示例实发校验通过。音频详情 404，视频校验 422 MODEL_UNAVAILABLE，图片校验 valid 且未提交。测试初版误以为校验必为 403 或 404，已按契约断言错误码。
- PASSED Playground 首轮导航等待不足导致验收脚本超时。等待新页面就绪、填写音频输入后校验通过。Playground 模拟视频、API 模拟图片、跨工作区禁止读取、无签名拒绝、签名 PNG 下载通过。停机重启后原账号、密钥、任务、下载和根证书可用，撤销后 401。独立 Python 脚本验证签名 MP4。测试账号和记录保留在本次专用卷，早期中断产生的测试 Key 不用于其他实例。
- PASSED make test-install 11 项，IP 分类、DNS 故障和生产反代配置仅模拟。实际 TLS 通过内部 CA 校验域名，临时 Chrome 仅为两个经验证的公钥配置例外。未测试系统默认信任。未逐一执行三种语言的复制示例。
- NOT RUN 独立 Linux 实机、外部 DNS、真实 NAT、正式证书申请或续期、Live 绑定、上传、估算、生成及压测。

## 发布前隐私检查

- PASSED 隔离 Mock 后端 81 项，安装向导 11 项，前端类型检查和 ESLint。管理员独立密码登录及退出验证通过。未执行 Live 生成、预估或上传。
- PASSED 工作树、暂存区及本机服务日志隐私检查。历史版本另行检查，不在报告中保存命中值或扫描原文。

## 架构文档校验

- PASSED 静态核对 FastAPI 路由与接口索引。51 项方法、路径和身份分类一致，包含 GET 30、POST 13、PATCH 6、DELETE 2。身份分类检查覆盖类型依赖及平台、会话、签名特例。
- PASSED README 与架构文档共 5 张 Mermaid 图通过本地 Chrome 明暗主题渲染检查。README、架构、接口索引与协议文档中的 60 个相对链接及锚点检查通过。
- NOT RUN 本次仅改文档，未逐个发起 HTTP 请求，未上传、估算或生成。

## 双语文档专项

- PASSED 核对两种语言的 51 个方法与路径、45 条模型 ID、分支、版本及快照，部署提示词各有 11 个文本块。两份首页、两份主提示词和七组指南中的 163 处相对链接及锚点可解析。英文文档 15 个 Bash、zsh、Python、Node.js 示例通过语法检查。
- PASSED 本地 Chrome + Mermaid 11 离线渲染中英文首页和架构文档各 5 张图，明暗主题共 20 次。
- NOT RUN 本轮未执行示例请求、安装、Mock 或 Live 生成，未申请证书或上传素材。文档中的既有验证结果沿用原记录。

## 界面及安装向导双语回归

- FAILED → PASSED 英文请求示例按钮与标签页部分同名，改为精确定位。安装测试原来固定匹配中文证书错误，现显式指定测试语言。对比两次配置时固定测试用的随机内部端口，实际安装仍自动分配。
- PASSED 本机 Chrome + Mock 完整回归 11 项通过、4 项跳过。覆盖登录、注册绑定、Key、权限、租户隔离、视频图片音频模拟任务、移动端、浏览器自动匹配、手动覆盖及刷新。切换时保留后台未保存的日额度和 Playground 提示词，切换前后校验请求体相同。测试截图未提交。首次 Chrome 生成测试图时卡住，结束该测试进程后复用本机已有的自制纸船 PNG。
- PASSED 再跑语言和 Schema 专项 5 项。离线拦截目录请求，检查历史快照的 45 个模型、77 个模式，逐项比对中英文切换前后的 JSON 示例。没有向 Lumina 发送示例。
- PASSED make test-install 14 项。本机 Docker 环境另执行两次 make install，分别从英文与中文启动，转为另一语言后在回环 Mock 最终确认处回车取消，均未创建实例。make web-check、Ruff、文档链接及本地敏感模式扫描通过。
- NOT RUN 跳过 3 项 Live 浏览器用例及 1 项独立 Docker 跨域浏览器用例。本轮没有重建部署、申请证书、执行真实上传、估价或生成。未运行全套后端故障回归。
