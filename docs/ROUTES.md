# HTTP 接口与业务规则索引

**简体中文** · [English](en/ROUTES.md)

[系统架构](ARCHITECTURE.md) · [API 参数与示例](API_CONTRACT.md) · [权限策略](WRITE_CONTROL.md) · [路由源码](../backend/app/api.py)

以下按 HTTP 方法与路径列出 FastAPI 显式注册的 51 个操作，包含探针、文档和签名下载。路径相对于部署的 API Base URL。大括号内为路径参数。运行时字段以部署实例的 `/openapi.json` 和当前模型定义为准。前端 SPA 页面、自动处理的跨域预检不计入。

## 身份与请求顺序

- **公开** 不要求登录。注册仍受部署开关和频率限制。
- **调用者** 使用浏览器会话或 Gateway Bearer。存在 Authorization 头时优先校验该头，失败不会退回会话。
- **会话** 仅接受登录 Cookie。**所有者** 允许个人工作区所有者或管理员会话。**管理员** 要求 admin 角色。**平台** 还必须属于 local 工作区。
- 会话写操作携带 `X-CSRF`。应用的 Gateway Key 用于客户接口。Lumina 官方 Key 只用于绑定。`/files` 使用独立签名。
- 请求经过可信 Host、来源和请求体检查。受保护路由校验账号、租户、Key 与速率限制，再执行业务规则。响应中的 `X-Request-ID` 可用于排查。

## 运行状态与文档

| 方法 | 路径 | 身份 | 行为 |
|---|---|---|---|
| GET | `/health` | 公开 | 返回进程状态、运行模式和注册开关 |
| GET | `/ready` | 公开 | 检查数据库、缓存和四类 Worker 心跳，未就绪返回 503 |
| GET | `/openapi.json` | 公开 | 返回带可信对外地址的全局 OpenAPI 定义 |
| GET | `/docs` | 公开 | API 直连时返回 Swagger。Web 同名路径显示控制台文档 |
| GET | `/swagger` | 公开 | 加载当前外部地址下的 OpenAPI |
| GET | `/metrics` | 管理员 | 返回 Prometheus 文本，记录访问审计 |
| GET | `/admin/provider` | 管理员 | 查看 Provider 状态、版本、能力、磁盘与进程上限。健康结果有短期缓存 |

## 账号与工作区

| 方法 | 路径 | 身份 | 行为 |
|---|---|---|---|
| POST | `/admin/register` | 公开 | 开放注册时创建独立租户与用户，201 并建立会话。用户名冲突返回 409 |
| POST | `/admin/login` | 公开 | 校验账号和密码，设置 HttpOnly Cookie，返回 CSRF 值 |
| GET | `/admin/me` | 会话 | 查看角色、工作区、规范 API 地址及渠道写入状态 |
| POST | `/admin/logout` | 调用者 | 清除当前会话及 Cookie。应用密钥撤销使用专用 DELETE 接口 |
| GET | `/admin/connection` | 所有者 | 读取绑定状态、模型数量、可用额度、刷新时间和授权方式 |
| POST | `/admin/connection` | 所有者 | 用 web、key、mock 或 refresh 启动对应环境的连接流程。202 后轮询连接状态 |
| DELETE | `/admin/connection` | 所有者 | 检查同步和在途任务，解绑后撤销本工作区应用密钥 |

## 模型、同步与部署

| 方法 | 路径 | 身份 | 行为 |
|---|---|---|---|
| GET | `/v1/models` | 调用者 | 按工作区、启用状态和授权范围返回 id、版本与模型定义 |
| GET | `/v1/models/{model_id}` | 调用者 | 读取单个模型。不可见时返回 404 |
| GET | `/v1/models/{model_id}/openapi.json` | 调用者 | 从动态分支构建当前模型的请求约束和示例。无可用动态契约时返回 422 |
| GET | `/admin/models` | 管理员 | 列出当前范围内模型，包含已停用项 |
| GET | `/admin/models/{model_id}/versions` | 管理员 | 查询可访问的历史参数快照 |
| PATCH | `/admin/models/{model_id}` | 平台 | 通过查询参数 enabled 启停模型并记录审计 |
| GET | `/admin/sync` | 所有者 | 返回当前目录同步状态、最近尝试、成功和下次时间 |
| POST | `/admin/sync` | 所有者 | 请求后台刷新个人或平台目录，返回 requested。结果仍需查同步状态 |
| GET | `/admin/deployment` | 平台 | 读取可信地址列表、当前地址、同步周期和版本 |
| PATCH | `/admin/deployment` | 平台 | 提交 api_url、sync_seconds 和 version。拒绝未登记地址，版本冲突返回 409 |

## 应用密钥与管理权限

| 方法 | 路径 | 身份 | 行为 |
|---|---|---|---|
| POST | `/admin/keys` | 所有者 | 校验生成及 API 渠道权限、模型范围、频率和期限，201 一次性返回完整密钥 |
| GET | `/admin/keys` | 所有者 | 查看密钥标识、前缀、范围、请求计数、期限和状态 |
| DELETE | `/admin/keys/{kid}` | 所有者 | 撤销本工作区密钥并记录审计，不能恢复 |
| GET | `/admin/control` | 平台 | 获取总开关、用户授权、用量、模型、Key 和并发容量 |
| PATCH | `/admin/control/gate` | 平台 | 用 enabled 和 epoch 切换写入，关闭时终止尚未发出的排队与准备任务 |
| PATCH | `/admin/control/users/{user}` | 平台 | 用 policy_version 更新用户、渠道、模型范围、日月预算和并发 |
| PATCH | `/admin/control/users/{user}/keys/{kid}` | 平台 | 校验 Key 归属和版本，调整启停、模型、RPM 和期限 |
| PATCH | `/admin/settings` | 管理员 | 更新当前租户的 retention、rpm 和 active_limit。Live 当前只接受 active_limit 为 1 |
| GET | `/admin/logs` | 管理员 | 查询审计记录，支持 q 检索 |

## 素材、校验和报价

| 方法 | 路径 | 身份 | 行为 |
|---|---|---|---|
| POST | `/v1/assets` | 调用者 | 受写入控制。接收 multipart 的 file 字段，校验后保存私有文件与元数据，201 返回素材 ID |
| GET | `/v1/assets/{asset_id}` | 调用者 | 读取本租户未过期素材的类型、大小与尺寸，缺失返回 404 |
| POST | `/v1/generations/validate` | 调用者 | 本地验证模式、版本、参数和素材。成功返回 valid、version、endpoint、assets、submitted=false |
| POST | `/admin/estimate` | 所有者 | Live 估算，可暂存素材。API 渠道需指定 X-Gateway-Key-Id。返回单次报价，不创建生成任务 |

## 异步任务、下载与用量

三类创建接口共享处理函数。调用方按模型的 `schema.endpoint` 选择路径。Live 提交需要同一请求体、一次性 `X-Approval` 和 `Idempotency-Key`。成功返回 202 和任务标识。列表支持 page、limit、status、q，详情包含事件时间线。查询范围由租户、媒体类型及 Bearer 的可见模型决定。

| 方法 | 路径 | 身份 | 行为 |
|---|---|---|---|
| POST | `/v1/videos/generations` | 调用者 | 校验视频模式、素材和审批后创建视频任务 |
| POST | `/v1/images/generations` | 调用者 | 创建图片任务，可按模型返回多个结果 |
| POST | `/v1/audio/generations` | 调用者 | 创建音频任务，按分支检查文本、音色与语言等字段 |
| GET | `/v1/generations` | 调用者 | 合并查询三类任务，按创建时间倒序 |
| GET | `/v1/generations/{tid}` | 调用者 | 查看单个任务的媒体类型、状态、事件与结果 |
| GET | `/v1/videos/generations` | 调用者 | 分页查询视频任务 |
| GET | `/v1/videos/generations/{tid}` | 调用者 | 获取视频任务详情 |
| GET | `/v1/images/generations` | 调用者 | 分页查询图片任务 |
| GET | `/v1/images/generations/{tid}` | 调用者 | 获取图片任务详情和多结果链接 |
| GET | `/v1/audio/generations` | 调用者 | 分页查询音频任务 |
| GET | `/v1/audio/generations/{tid}` | 调用者 | 获取音频任务详情 |
| GET | `/files/{tid}` | 签名 | 验证 expires、sig 和 index。download 可切换附件模式。无效或过期返回 403，已清理文件返回 410 |
| GET | `/v1/usage` | 调用者 | days 可选 1–365 天，默认 7 天。返回任务统计、按日趋势及 Key 分组，requests 是累计鉴权请求量 |
| POST | `/admin/tasks/{tid}/review` | 管理员 | 仅限本租户。按当前状态执行 retry_download、resume_poll、attach 或 close。非法转换返回 409 |

## 常见分支与客户端处理

| HTTP | 场景 | 推荐处理 |
|---|---|---|
| 401 | 未登录、Key 无效或已撤销 | 重新登录或更新密钥 |
| 403 | 权限、来源、审批或签名不符 | 查看 error.code，先核实身份与写入策略 |
| 404 | 对象不存在、其他租户或不在可见范围 | 先从当前身份的目录或列表确认可见性 |
| 409 | 版本过期、幂等冲突、非法状态转换 | 重新读取最新对象，检查原提交是否受理 |
| 413 / 422 | 请求过大、字段错误、模式或模型不可用 | 以动态 Schema 为准。校验遇到 MODEL_UNAVAILABLE 也要核实白名单 |
| 429 | 请求速率、队列容量或日月预算受限 | 按错误码区分短时拥塞和预算不足，避免循环提交 |
| 503 | 依赖或 Worker 未就绪 | 查看 ready 各项及对应容器状态 |

**只想验证接入时**，用同一个 Gateway Key 依次读取模型列表、动态模型契约，再调用校验接口，确认 `submitted=false`。可复制练习见[使用手册](USER_MANUAL.md)。
