# Gateway API v1

**简体中文** · [English](en/API_CONTRACT.md)

[按方法、路径和角色查询全部接口](ROUTES.md) · [查看业务流程与任务状态](ARCHITECTURE.md)

## 0.5 公开地址与同步

GET /admin/deployment 返回 api_url、allowed、web、sync_seconds 和 version。仅平台管理员可访问。PATCH 同一路径提交 api_url、sync_seconds 和读取时的 version，需 X-CSRF。地址必须在部署信任列表内，周期为 60 至 604800 的整数秒，并发覆盖返回 409。写入后服务端立即生效，控制台轮询更新。已签发 URL 在原地址按原有效期使用，切换时保留原入口至少 5 分钟。

GET /admin/sync 返回当前工作区 status、last_attempt、last_success、next_at、next_seconds 和 failure。POST /admin/sync 请求立即同步，当前租户的所有者可用。成功时间加同步周期即下一次计划时间，失败保留快照，5 分钟后重试。调度器按 5 秒轮询，个人工作区按到期顺序逐个启动，繁忙时实际开始可能更晚。

Swagger 在 /swagger，OpenAPI 在 /openapi.json，模型文档沿用 /v1/models/{id}/openapi.json。客户端在外部地址后追加路由，反代前缀只保留一次。可通过环境变量 LUMINA_API_BASE 指定 examples 脚本的目标。不要把 Bearer 或审批令牌放在 URL 中。

## 个人连接 0.3

POST /admin/register 接收 username 与 password，创建个人租户并建立会话。用户名 3–48 位，密码 12–128 位。写请求需会话 CSRF。连接和密钥管理不接受 Gateway Bearer 代替登录。

| 方法 | 行为 |
|---|---|
| GET /admin/connection | 当前工作区的绑定状态、显示名、余额、同步时间、模型数量和可用授权方式 |
| POST /admin/connection | method 可选 web、key、refresh，Mock 可选 mock 或 refresh。仅 key 方式传 api_key。202 表示后台启动，轮询 GET 检查 busy、status |
| DELETE /admin/connection | 解绑个人连接并吊销该工作区所有 Gateway Key |
| GET、POST /admin/keys 及 DELETE /admin/keys/{id} | 管理员或个人所有者管理各自工作区的应用密钥 |

客户可以在开启写入后为自己绑定的账号发起估算和单次审批。实际写入状态以 /admin/me 与 [管理员开关](WRITE_CONTROL.md) 为准。

## 动态模型接口 0.2

先请求 GET /v1/models，使用有权限的 id、version 和 schema.default_mode。schema.branches 按模式列出 fields、required、fixed、example、billing。模式键与 CLI type 可能不同。提交 model、mode、schema_version 和 model_parameters，后者采用对应 example 的结构。固定字段由网关注入，禁止覆盖。旧版顶层字段仅用于兼容视频模式。

| 接口 | 行为 |
|---|---|
| GET /v1/models/{id}/openapi.json | 按当前模型、模式与版本生成的 OpenAPI 3.1，需当前模型权限 |
| POST /v1/generations/validate | 本地校验，不上传、估算或排队，过期版本返回 409 |
| POST /v1/videos/generations、/v1/images/generations、/v1/audio/generations | 使用 schema.endpoint，异步返回 202，Live 默认返回 403 |
| GET 上述路径及其 /{id} | 当前媒体的列表或详情，按租户和模型权限过滤 |
| GET /v1/generations、/v1/generations/{id} | 三类合并历史。media 指示结果类型，output.urls 包含全部签名地址，output.url 保留首个结果 |
| POST /admin/sync、GET /admin/sync | 后台刷新、读取状态。初始周期由 SYNC_SECONDS 提供，默认 21600 秒，保存后使用数据库设置 |
| GET /admin/models/{id}/versions | 历史规范化快照。禁用开关和已有 Key 的模型列表在刷新时保留 |

在项目根目录使用本机虚拟环境，先将网关密钥存入 LUMINA_KEY。以下脚本只读取模型或校验请求。

```bash
.venv/bin/python examples/catalog.py
.venv/bin/python examples/catalog.py seedance-mini x2v --validate
.venv/bin/python examples/catalog.py 7706155211795485567 t2i --validate
.venv/bin/python examples/catalog.py 5539853631544672200 t2a
```

音色须由调用者选择，显式 language 必须在该声音的 languages 内，空字符串自动识别。用 --params 文件名传入完整参数对象。替换示例中的素材占位符，img 和首尾帧使用本租户素材 ID，数组按顺序传入，mm 也只接受本地素材 ID 数组。只有另行开启写入且明确允许暂存后，管理员估算才把本地引用转换为 Store ID。Seed Audio 按秒计费只开放校验。Seedance 2.5 标准、草稿、定稿独立选模式。草稿固定 480p，定稿填写本租户已成功草稿的网关 ID 到 draft_parent。估算和 Worker 分别重新检查上游阶段、过期状态、是否允许定稿与草稿标识，每个阶段需要独立确认和一次性报价。禁止直接传入上游 draft_task_id。

## 兼容接口与通用规则

以运行中的 [Mock OpenAPI](http://127.0.0.1:8000/docs) 或 [Live OpenAPI](http://127.0.0.1:18001/docs) 为准。管理端与客户端共享任务格式。所有时间为带偏移的 ISO 8601，签名截止点为 Unix 秒。

| 方法与路径 | 说明 |
|---|---|
| GET /health、/ready | 进程状态与基础设施 / Worker 心跳，依赖未就绪时 503。上游健康另查。 |
| GET /v1/models 和 /v1/models/{id} | 返回当前租户、Key 有权使用的启用别名与 schema.options。使用 id 作为 model。 |
| POST /v1/assets、GET /v1/assets/{id} | multipart 的 file 字段。201 返回 id、尺寸，GET 返回本租户未过期的元数据。 |
| POST /v1/videos/generations | 202 返回内部 ID 和当前状态。JSON 禁止额外字段。 |
| GET /v1/videos/generations | page 从 1 起，limit 1–100，status 精确过滤，q 搜索任务、模型或请求 ID。返回 items、more、page。 |
| GET /v1/videos/generations/{id} | 返回事件、去除提示词的输入摘要、模型版本、时间、错误、mode 和 output。 |
| GET /v1/usage | days 1–365。任务、耗时、分辨率、来源、成功失败与按日序列。requests 为 Key 全生命周期已鉴权请求量。 |
| GET /files/{id} | 仅使用 output.url，支持 Range，附加 &download=true 可下载。短时链接等同读取许可，五分钟后重新查任务。 |
| /admin/login、me、logout | 登录、当前会话、退出。会话写入带 X-CSRF。 |
| /admin/keys、models、sync、provider、estimate、logs、settings | 管理员签发或撤销密钥、模型开关与同步、健康、预估、审计及租户设置。 |
| POST /admin/tasks/{id}/review | 管理员可 retry_download、resume_poll，或在提交未知时 attach 已核实的 upstream_id 或 close。本地关闭不能撤销上游任务。 |
| GET /metrics | 管理员登录会话读取的 Prometheus 文本。 |

## 鉴权与幂等

从 API Keys 复制新密钥，保存在秘密管理器或本机当前终端环境变量 LUMINA_KEY。API Key 只能访问客户接口。不要用 Lumina 上游密钥调用网关。

POST 的 Idempotency-Key 在同租户内唯一。相同键与规范化输入返回原任务，键相同输入不同返回 409。网络中断后沿用原键。Mock 可省略键，每次会创建新任务。Live 必须有键且仅允许获批的单次请求。每次响应提供 X-Request-ID，创建请求的 ID 在任务和审计中可追踪。

## Mock 实例

在项目根目录用 zsh 设置本次会话的密钥，不要写进命令历史。

```zsh
read -rs 'LUMINA_KEY?Gateway key: '; echo; export LUMINA_KEY
export BASE=http://127.0.0.1:8000
export IDEM="$(uuidgen)"
```

### curl

```bash
curl -fsS -H "Authorization: Bearer $LUMINA_KEY" "$BASE/v1/models"
curl -fsS -H "Authorization: Bearer $LUMINA_KEY" -H "Idempotency-Key: $IDEM" \
  --json '{"model":"mock-video","mode":"text-to-video","prompt":"A calm lake","duration":3,"resolution":"480p","aspect_ratio":"16:9"}' \
  "$BASE/v1/videos/generations"
# 将 TASK_ID 设为返回的 id
curl -fsS -H "Authorization: Bearer $LUMINA_KEY" "$BASE/v1/videos/generations/$TASK_ID"
curl -fsS -H "Authorization: Bearer $LUMINA_KEY" "$BASE/v1/usage"
```

图生视频示例用 `cd frontend && node fixture.mjs && cd ..` 生成项目测试图。以下操作只在本机网关创建素材。

```bash
curl -fsS -H "Authorization: Bearer $LUMINA_KEY" -F file=@.local/boat.png "$BASE/v1/assets"
```

创建时改用 image-to-video，reference_assets 填只有一个该素材 ID 的数组，换新幂等键。参考文件必须与提交者属于同一租户。固定测试片规格不随模拟参数变化。

### Python 3.12

使用项目 .venv/bin/python，示例新建一次 Mock 任务。

```python
import os, time, uuid, httpx
url = os.environ["BASE"] + "/v1/videos/generations"
with httpx.Client(headers={"Authorization": "Bearer " + os.environ["LUMINA_KEY"]}) as c:
    key = str(uuid.uuid4())
    body = dict(model="mock-video", mode="text-to-video", prompt="A calm lake",
                duration=3, resolution="480p", aspect_ratio="16:9")
    job = c.post(url, headers={"Idempotency-Key":key}, json=body).raise_for_status().json()
    for _ in range(30):
        job = c.get(url + "/" + job["id"]).raise_for_status().json()
        print(job["id"], job["status"])
        if job["status"] in {"succeeded","failed","submission_unknown","review","download_failed"}:
            break
        time.sleep(2)
```

### JavaScript

使用 Node 22 的 ES module 环境。

```js
const url = process.env.BASE + "/v1/videos/generations"
const headers = {Authorization: "Bearer " + process.env.LUMINA_KEY}
const response = await fetch(url, {
  method: "POST", headers: {...headers,"Content-Type":"application/json","Idempotency-Key":crypto.randomUUID()},
  body: JSON.stringify({model:"mock-video", mode:"text-to-video", prompt:"A calm lake",
    duration:3, resolution:"480p", aspect_ratio:"16:9"})
})
if (!response.ok) throw Error(String(response.status))
const {id} = await response.json()
const task = await (await fetch(url + "/" + id, {headers})).json()
console.log(id, task.status)
```

## Live 兼容视频门禁

先用 GET /v1/models 核对可选项，显式传 resolution、aspect_ratio、frames，省略 duration。兼容别名 seedance-mini，使用单阶段 x2v，固定随机种子 -1 与音频开启。纯文本不传素材，单图是参考图，不能保证首帧完全一致。禁止任意原生字段。schema_version 可钉住版本，版本不一致返回 409。已有上游 ID 按原任务继续。

所有者授权暂存后以最终请求 POST /admin/estimate。用于 Bearer 提交时，估价请求必须附 X-Gateway-Key-Id 指定所属 Key 的标识。返回 estimate、available、invocations 及敏感 quote，十分钟有效。操作者逐次核对提示词、素材、模型、规格、次数和消耗，明确同意后使用同一 JSON、X-Approval 及 Idempotency-Key 创建。建议采用 Playground 已实现的交互。报价一次性消费，输入变化或超期需重新估算。认证失效、额度不足、上游估算失败均停止。严禁自动确认。

## 状态与错误

状态为 queued、preparing、submitting、running、downloading、download_retry、succeeded、failed、submission_unknown、review、download_failed。后面三种异常处理状态需要人工介入，不能用新幂等键自动重发。output 仅在验证过且文件仍存在时可用。停止轮询不代表取消。

错误结构包括 error.code、message、retryable、request_id。401 未授权，403 无权限或 CSRF，404 资源不可见，409 冲突，413 超限，422 参数不支持，429 限流或队列满，503 依赖异常。429 提供 Retry-After。Webhook、远程 URL 输入和主动取消未开放。
