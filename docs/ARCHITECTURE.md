# Lumina API Gateway 架构与业务流程

**简体中文** · [English](en/ARCHITECTURE.md)

[首页总览](../README.md#系统架构) · [全部 HTTP 接口](ROUTES.md) · [API 协议](API_CONTRACT.md) · [权限管理](WRITE_CONTROL.md) · [部署手册](DEPLOYMENT.md)

网关采用模块化 FastAPI 应用和独立 Worker。客户应用只持有 Gateway API Key。用户在工作区绑定官方账号，网关按这个工作区的权限、模型快照和凭证执行任务。一个部署实例使用 Mock 或 Lumina 其中一种 Provider。

## 组件与边界

| 组件 | 负责的业务 | 代码入口 |
|---|---|---|
| React 控制台 | 登录、个人连接、模型表单、任务历史、用量和管理页面 | [main.tsx](../frontend/src/main.tsx)、[Control.tsx](../frontend/src/Control.tsx)、[SchemaExplorer.tsx](../frontend/src/SchemaExplorer.tsx) |
| Web 与反向代理 | 分发静态资源，将同域 API 请求交给网关，分域时注入浏览器使用的 API 地址 | [nginx.conf](../deploy/nginx.conf)、[runtime.sh](../deploy/runtime.sh) |
| FastAPI | HTTP 鉴权、参数校验、报价审批、任务创建、查询与文件交付 | [api.py](../backend/app/api.py) |
| 权限策略 | 总开关版本、用户、渠道、模型、Key、额度、并发和调用前复核 | [policy.py](../backend/app/policy.py) |
| 工作区与目录 | 管理个人凭证、发现模型、保存版本、构建参数定义 | [connections.py](../backend/app/connections.py)、[registry.py](../backend/app/registry.py)、[catalog.py](../backend/app/catalog.py) |
| 后台执行 | 投递事件、领取任务、提交、轮询、下载和恢复 | [jobs.py](../backend/app/jobs.py) |
| Provider | 统一模拟服务和官方 CLI 的调用方式、输入映射与错误处理 | [providers.py](../backend/app/providers.py) |
| 文件和基础设施 | 文件校验、租户目录、数据库连接、签名、外部地址和同步时钟 | [storage.py](../backend/app/storage.py)、[core.py](../backend/app/core.py)、[deployment.py](../backend/app/deployment.py) |

**部署方式。** Mac 开发环境由 Vite 代理浏览器请求，API 和 Worker 在宿主机运行。单机 [Docker Compose](../docker-compose.yml) 启动 Web、API、四类 Worker、PostgreSQL 和 Redis，共 8 个基础服务。向导托管 Caddy 时另加 edge。已有 HTTPS 代理由部署方配置。Web 根路径的 `/docs` 打开控制台文档，直连 FastAPI 的 `/docs` 和 `/swagger` 打开 Swagger。

**地址选择。** 浏览器优先使用 `UI_API_URL`，留空走同源。管理员从部署信任列表选择规范 API Base URL，服务端用它构建 OpenAPI、示例和签名下载地址。切换地址不会把已有浏览器凭证自动转发到新域名。API 前缀由外部代理剥离一次，域名不从任意请求头推断。

## 数据存储与隔离

| 位置 | 保存内容 | 失效或恢复方式 |
|---|---|---|
| PostgreSQL | 租户、用户、Key 摘要、加密连接、模型版本、任务、事件、用量、审计、写入开关与部署配置 | 任务状态以数据库为准。迁移见 [Alembic](../backend/alembic/versions)。备份时保留匹配的实例 SECRET |
| Redis | 会话、限流计数、加密报价、并发槽、心跳、任务 ID 与版本 | 队列消息可从数据库待投递事件恢复。会话和报价丢失时需重新登录或重新审核 |
| 私有文件目录或卷 | 参考素材、生成结果及模拟媒体 | 按租户和对象键定位。文件按保留期清理，链接过期与文件删除是两件事 |
| CLI 运行环境 | 实例安装元数据及凭证目录，个人调用使用隔离的临时 HOME | 个人凭证按工作区解密加载，正常退出删除临时目录。限制宿主机权限并保护备份 |

每次注册建立个人租户和所有者。管理员有全局策略入口，但普通任务查询和人工复核仍按当前租户过滤。**同一工作区内，Key 的模型白名单限定可见历史，并不进一步限定为只看该 Key 创建的任务**。需要隔离两名客户时应使用两个工作区。密钥保管和备份边界见[安全说明](SECURITY.md)。

<a id="sync"></a>
## 一、账号绑定与模型同步

```mermaid
flowchart TD
    U["工作区所有者绑定或手动刷新"] --> B["获取工作区同步锁"]
    D["Dispatch 检查到期工作区"] --> B
    B --> C["隔离 CLI 环境 · 核对官方身份与余额"]
    C --> M["按媒体读取目录、detail、Skill 和所需音色"]
    M --> V{"身份一致且定义可用？"}
    V -->|否| F["保留原连接与快照，记录失败"]
    V -->|是| T["事务发布凭证、版本快照与可见目录"]
    T --> UI["Playground 动态表单"]
    T --> API["参数校验与 CLI 映射"]
    T --> DOC["模型 OpenAPI 与代码示例"]
```

1. Live 可在支持本机回调的 Mac 上通过浏览器授权。远程用户使用 HTTPS 手动绑定官方 Key。Mock 只支持模拟连接和刷新。绑定请求返回 202，客户端再查连接状态。
2. 发现模型时按模式解析字段、固定值、必填项、素材类型和计费方式。`visible_models` 按租户、当前版本和启用状态提供可见目录。目录可见不保证官方会受理生成。
3. Dispatch 约每 5 秒检查同步是否到期，默认周期 6 小时，可设 60–604800 秒。失败后约 5 分钟再试，繁忙时可能延后。工作区同步与平台目录分别记录时钟。
4. 版本变化后，带旧版本的请求可能返回 409。客户端应重新获取模型定义并让用户复核。替换或解绑前必须处理未完成任务。解绑撤销该工作区 Gateway Key，官方 Key 的撤销仍由用户在官方平台操作。

<a id="validate"></a>
## 二、参数校验与写入授权

```mermaid
flowchart TD
    W["网页会话 + CSRF"] --> I["校验身份、租户状态和限流"]
    K["Gateway Bearer"] --> I
    I --> V["匹配可见模型、Schema 版本、模式与素材"]
    V -->|只校验| R["返回 valid 和 submitted=false"]
    V -->|申请 Live 生成| G["检查总开关、用户、渠道、模型与目标 Key"]
    G --> E["所有者申请估算 · 可能暂存素材"]
    E --> Q["10 分钟报价 · 等待单次确认"]
    Q -->|同意| S["携带审批与幂等键提交"]
    Q -->|取消或过期| X["不创建新任务"]
```

| 操作 | 业务影响 |
|---|---|
| `POST /v1/generations/validate` | 只在网关校验。核对动态字段、版本及已有素材引用，不上传、不预估、不入队。通过校验仍可能因为写入权限或预算不足无法生成 |
| `POST /v1/assets` | 受写入策略保护。把提交的文件校验并写入本租户私有存储，返回素材 ID |
| `POST /admin/estimate` | 仅所有者或管理员会话可用。校验上游身份，必要时暂存素材并加密保存 Store ID，再估算和检查预算。Mock 不走报价流程 |
| 三类生成 POST | Live 要求 `Idempotency-Key` 和 `X-Approval`。Mock 可直接创建模拟任务，仍受写入策略约束 |

**权限组合。** Bearer 头优先于浏览器会话。会话写请求需要 `X-CSRF`。用户停用或租户停用会阻止认证后的访问。关闭写入总开关、生成授权或对应渠道会阻止新写入，仍允许符合条件的查询和本地校验。模型范围取工作区可见范围、用户授权与 Key 授权的交集。用户模型范围为 null 表示继承，空列表表示全部拒绝。

**API 审批。** 为程序调用申请估算时，所有者用 `X-Gateway-Key-Id` 指定本人的目标 Key 标识。应用用对应 Bearer 提交。未指定目标 Key 的报价属于会话渠道。报价绑定租户、用户、目标 Key、请求摘要、模型版本、开关版本和账号。Redis 中的报价一次性取出，提交不匹配时也可能已失效。按秒计费且无法预先确认总价的模式只开放校验。草稿和定稿分别审批，定稿只接受同租户、已成功且匹配的草稿。

**运行时关闭写入。** 开关保存在数据库。关闭时递增版本，终止未发出的排队和准备中任务。实际写入调用前再次核验版本和权限。已经开始的调用可能使关闭等待，以上层事务提交为生效点。已被上游接收的任务继续查询与下载。重新开启不会恢复旧报价。详见[权限与额度](WRITE_CONTROL.md)。

<a id="delivery"></a>
## 三、异步生成与交付

```mermaid
sequenceDiagram
    participant U as 客户端
    participant A as FastAPI
    participant D as PostgreSQL
    participant Q as Dispatch 与 Redis
    participant W as Worker
    participant L as Provider
    U->>A: 提交已确认请求
    A->>D: 检查幂等性和预算
    alt 允许重放的相同请求
        D-->>A: 已有任务
    else 新请求
        A->>D: 同事务写任务、用量、审计和待投递事件
    end
    A-->>U: 202 与任务 ID
    D-->>Q: 读取到期事件
    Q->>W: 投递任务 ID 与版本
    W->>L: Submit 复核并提交
    L-->>W: 上游任务 ID
    W->>D: 保存状态和下一次轮询事件
    loop 到期后经队列调度
        W->>L: Poll 查询已有任务
        W->>D: 记录进度或加密结果来源
    end
    W->>W: Asset 下载、验证并写入私有目录
    W->>D: 保存文件键与成功事件
    U->>A: 查询任务详情
    A-->>U: 状态、时间线与短时签名链接
    U->>A: 凭签名读取指定文件
```

### 入队与用量

- 同一租户内先按幂等键查询。身份、Key、媒体和请求摘要匹配时返回原任务，不重复预留。主体或摘要冲突返回 409，媒体路径不匹配返回 422。网络超时应先查询，重试沿用原键。
- 新任务在数据库事务锁内检查排队容量和日月预算。Live 按报价预留，Mock 每任务计 1。用量按 UTC 入队日/月归属，留空不限，0 表示不分配。实际费用存在时优先使用，否则使用预留。明确未提交的失败释放预留，已提交或结果未知时保守保留。网关统计不能替代官方账单。
- 任务、首条事件、用量记录、审计和 `outbox_events` 一起提交。Dispatch 每轮按租户交错取最多 40 条到期事件，循环间隔约 220 毫秒。队列只传任务 ID 和版本，未确认事件约 8 秒后可再投递。
- Worker 通过版本、状态、行锁与 150 秒租约领取任务。并发取实例、租户与用户上限共同允许的范围。未获得并发槽时延后；超过一小时仍未领取的排队任务在领取时失败。CLI 和下载另有并发限制。Mac 开发栈默认两个 Mock Submit 进程，Compose 默认一个。

### 状态变化和异常恢复

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> PREPARING
    PREPARING --> SUBMITTING
    SUBMITTING --> RUNNING: 已保存上游 ID
    SUBMITTING --> SUBMISSION_UNKNOWN: 无法确认是否提交
    SUBMISSION_UNKNOWN --> RUNNING: attach
    SUBMISSION_UNKNOWN --> FAILED: close
    RUNNING --> REVIEW: 轮询需要复核
    REVIEW --> RUNNING: resume_poll
    RUNNING --> FAILED: 上游失败
    RUNNING --> DOWNLOADING: 已有结果来源
    DOWNLOADING --> DOWNLOAD_RETRY: 可重试
    DOWNLOAD_RETRY --> DOWNLOADING
    DOWNLOADING --> DOWNLOAD_FAILED: 无法继续下载
    DOWNLOAD_FAILED --> DOWNLOAD_RETRY: retry_download
    DOWNLOADING --> SUCCEEDED
    QUEUED --> FAILED: 过期或权限变化
    PREPARING --> FAILED: 复核失败
    SUCCEEDED --> [*]
    FAILED --> [*]
```

图中列出主要路径。API 返回的状态使用小写。Submit 在发出 Live 请求前重新核对账号、报价、审批期限、模型版本、策略与草稿来源。轮询使用退避与抖动。租约到期时，有结果来源则重试下载，有上游 ID 则恢复轮询。提交中丢失确认时进入人工核对，禁止盲目重新生成。

| 需要关注的状态 | 操作及边界 |
|---|---|
| `submission_unknown` | 核实上游后用 `attach` 关联已确认的 ID，或用 `close` 关闭本地记录。关闭不撤销上游操作 |
| `review` | 用 `resume_poll` 恢复对原上游 ID 的查询 |
| `download_failed` | 用 `retry_download` 重新下载，避免再次调用生成接口 |

### 文件交付

Asset 校验来源与媒体，逐个保存结果，失败时清理本次已落盘的部分文件。任务查询按当前可信 API 地址签发约 5 分钟有效的链接。`output.urls` 包含所有结果，`output.url` 兼容首个结果。下载接口验证任务成功状态、租户相关签名、文件索引和到期时间。已签发的链接在有效期内可独立使用，不要记录或转发。过期后重新查任务，文件已清理则无法通过换链接恢复。

## 运行与扩展

`/health` 查看进程与运行模式，`/ready` 检查 PostgreSQL、Redis 及四类 Worker 心跳。上游状态另查 `/admin/provider` 和 `/admin/connection`。排查时先用请求 ID、任务时间线和审计关联操作，再决定是否复核。参阅[测试报告](TEST_REPORT.md)和[已知限制](KNOWN_LIMITATIONS.md)。

当前是单机部署。接入新 Provider 应实现协议、规范化 Schema 和授权校验，并补全模拟契约测试。多机共享对象存储、跨节点高可用、Webhook 与自动账单对账属于后续扩展。
