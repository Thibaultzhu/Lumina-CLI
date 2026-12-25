# Lumina API Gateway 使用手册

**简体中文** · [English](en/USER_MANUAL.md)

第一次使用请先向部署者确认控制台地址、API Base URL、环境和注册状态。还没有服务时，按[安装手册](DEPLOYMENT.md)启动 Mock。需要 AI 协助时使用[部署提示词](DEPLOYMENT_PROMPT.md)。

## 切换界面语言

登录页与控制台顶部可选择「自动」「简体中文」或「English」。自动模式按浏览器偏好顺序选择中文或英文，均不匹配时使用英文。选择会保存在当前浏览器的本站存储中，并同步至同源标签页。清除站点数据后恢复自动。首次升级使用自动模式，旧版按钮的选择需重新设置。切换时无需重新登录，也无需重新填写提示词。模型 ID、参数名、接口路径、用户输入和原始响应保持原样。

## 先判断哪些操作会消耗额度

| 操作 | Mock | Live |
|---|---|---|
| 登录、看目录、API 文档、生成 Gateway Key | 仅本实例 | 不提交生成 |
| 绑定与同步 | 模拟连接 | 向官方验证账号和读取元数据，需用户授权 |
| 本地校验 | 返回参数检查结果 | 在 Gateway 校验，不上传、不预估、不入队 |
| 选择素材、上传、预估 | 仅测试数据 | 可能写入本地或暂存至上游，涉及素材授权，零消耗练习跳过 |
| Generate 或确认提交 | 模拟任务，计内部用量 | 可能扣除真实 credits，须核对报价并明确批准每一次 |
| 查询与下载已完成任务 | 测试文件 | 不会因此再次生成，仍受访问权限和留存限制 |

只做免费练习时，使用文中的本地校验按钮或 `POST /v1/generations/validate`。不要点击生成、上传或 Estimate & review。目录中能看到某模型只表示当前可见，不能据此推断官方 Key 的写入权限或生成成功率。

## 普通用户

### 1. 登录与连接

1. 在部署者提供的控制台打开登录页。已有平台账号直接登录。允许注册时点击「创建个人账号」，用户名 3–48 字符，首位为英文字母或数字，其余还允许下划线、点、短横线。密码 12–128 字符。不要使用 Lumina 官方密码。私有部署关闭注册时联系管理员，勿借用管理员账号。
2. 注册后进入「Lumina 账号」。Mock 点「连接模拟账号」，不要输入真实密钥。Live 在支持本机回调的 Mac 上可点「一键连接 Lumina」，仅在官方浏览器页面核对账号和授权。远程部署或未显示按钮时，用下一步。
3. 点击「获取 Lumina API Key」，进入[官方密钥管理](https://ai.byteplus.com/lumina/en/keys)，登录自己的账号，创建并复制官方 Key。确认当前是可信 HTTPS 站点或受控本机后，返回「Lumina 账号」密码框粘贴，点击「验证并绑定」。平台不能静默代你在官方签发密钥。
4. 等到状态「已同步」。检查显示的身份、可用额度及模型数量。余额显示横线时表示信息不可用。点「刷新额度和模型」重新读取，失败先核实官方 Key 是否过期、权限是否改变。不要连续发起绑定。
5. 需要更换账号前先处理在途任务。解绑会撤销该工作区 Gateway Key，官方 Key 须到官方页面另行撤销。新账号要重新同步、签发并更新调用方。

### 2. Playground 与素材

1. 打开 Playground，核对环境标识和当前工作区。初学建议选择 Mock image，模式 t2i，填写 prompt 和 count（1–3）。点击「本地校验」，看到「未提交生成」即可结束免费练习。
2. 切换视频模型时重新选模式。Mock 视频使用兼容表单，可选文生视频或图生视频，选比例、分辨率、时长并输入提示词。图生视频需有权使用的参考图。Mock audio 使用 t2a，填写 text。切换模型后以新表单为准。
3. Live 的模型和模式随账号及版本变化。按必填标记选择尺寸、时长、音色和语言。检查素材类型、大小和数量，首尾帧注意顺序。不要粘贴外部私有下载地址。带素材的流程应先获得上传及暂存授权。不可用模式请看页面原因，部分按秒计费模式仅开放校验。
4. 仅希望体验完整结果时，核实为 **Mock**，点击 Generate。视频、图片、音频分别返回模拟 MP4、PNG、WAV，内容不会按提示词真实渲染。
5. 在获准的 Live 任务中，先确认用户和渠道已开通，再选 Estimate & review。逐项核对模型、模式、输入、次数、预估 credits 和剩余额度。不同意则取消。确认一次只对应本次报价。改参数、报价到期、权限变化时重新审核。草稿和定稿是两次独立操作。

### 3. 任务、下载与用量

在 Tasks 或 History 按任务 ID 查找，展开时间线。排队时先查看并发限制。成功后预览并下载，多结果逐个保存。签名链接约 5 分钟有效，过期可重新打开任务获取新链接。链接等同短期读取许可，不要转发。文件超过实例留存期可能无法恢复，尽早保存。

提交结果未知时记录请求 ID、任务 ID 和时间，交管理员对账，切勿重新点击。下载失败优先重试下载。Usage 中查看日期、任务、成功失败和 Key 请求统计。被鉴权的查询也可能计入请求次数。网关预算与共享官方余额可能不同，最终费用核对官方账单。

## API 开发者

### 1. 签发和保存

进入 API Keys，点 Create key，设置应用名称、每分钟请求数（1–1200）、有效天数（1–365），仅勾选需要的模型，点 Issue key。练习仅选 mock-image。完整的 `lg_` 值只展示一次，放入服务端密钥管理器。不要放进网页脚本、聊天、URL、Git 或截图。`key_` 开头的标识用于管理及审批，不能用于 Bearer 鉴权。丢失时创建新 Key，替换调用方后撤销旧 Key。

### 2. 可复制的零消耗 HTTP 练习

在已启动的本机 Mock 使用 Python 3。这里的本机 HTTP 指安装入口 1，不能将入口 5 的 HTTPS 域名直接填入此脚本。双域演练见[部署手册](DEPLOYMENT.md)。先复制下面整段保存为本地 `validate_demo.py`，在可信交互终端运行 `python3 validate_demo.py`。输入安装向导显示的 API 地址（不含 /v1），再盲输 Gateway Key。若终端不能隐藏输入则退出。示例限制在回环 HTTP，使用动态版本，不跟随重定向。不会创建任务。

```python
import getpass
import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit

base = input("Mock API Base URL > ").strip().rstrip("/")
u = urlsplit(base)
if u.scheme != "http" or u.hostname != "127.0.0.1" or not u.port or u.netloc != f"127.0.0.1:{u.port}" or u.path or u.query or u.fragment:
    raise SystemExit("请使用本机 Mock 回环地址和端口")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
with client.open(base + "/health", timeout=10) as response:
    if json.load(response)["mode"] != "mock":
        raise SystemExit("仅用于 Mock")
key = getpass.getpass("Gateway Key > ")
if not key.startswith("lg_"):
    raise SystemExit("请使用 Gateway Key")

def request(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    req = urllib.request.Request(base + path, data=data, headers=headers)
    with client.open(req, timeout=10) as response:
        return json.load(response)

models = request("/v1/models")
model = next((m for m in models if m["id"] == "mock-image"), None)
if not model:
    raise SystemExit("此 Key 未获得 mock-image")
body = {"model": model["id"], "mode": "t2i", "schema_version": model["version"],
        "model_parameters": {"prompt": "Clouds over hills", "count": 1}}
result = request("/v1/generations/validate", body)
print("valid", result["valid"], "submitted", result["submitted"])
try:
    request("/v1/models/mock-audio")
except urllib.error.HTTPError as error:
    print("mock-audio HTTP", error.code)
else:
    print("此 Key 也可读取 mock-audio，请复核模型白名单")
```

预期看到 `valid True submitted False`。仅选图片时音频应返回 403 或 404。先由管理员确认音频模型已启用，才能用差异证明网关范围限制。该练习不验证 Lumina 官方 Key 的真实生成限制。练习后撤销临时 Key。

### 3. 接入自己的应用

- 控制台 API Documentation 选择模型和模式，切换「校验 cURL」「校验 Python」「校验 Node.js」。核对域名和前缀。`GET /v1/models` 返回有权访问的 id、version、schema.endpoint 和 branches。动态模型可查询 `GET /v1/models/{id}/openapi.json`。兼容 mock-video 使用顶层视频字段，参考[协议](API_CONTRACT.md)。
- 先校验。获授权后素材用 `POST /v1/assets` 的 multipart 字段 file，使用返回的本租户素材 ID。Live 由所有者登录后用会话和 X-CSRF 调用 `POST /admin/estimate`，API 渠道加 X-Gateway-Key-Id，值为目标 key_ 标识。严禁自动确认报价。
- 仅在明确批准后向 schema.endpoint 提交相同请求体，使用 Bearer、一次性 X-Approval 和唯一 Idempotency-Key。视频、图片、音频分别使用 `/v1/videos/generations`、`/v1/images/generations`、`/v1/audio/generations`。202 表示受理，保存 id。超时后先查历史，同一请求沿用原幂等键。
- 间隔几秒查询 `GET /v1/generations/{id}`，成功后下载 output.urls。用量可读 `GET /v1/usage?days=7`。不要在日志记下原始响应中的签名 URL 或密钥。

## 管理员

1. 向导部署使用 admin 和该实例的初始密码文件。首次登录先核实环境、注册策略、工作区和 Live 开关。不要让客户共用管理员账号。私有初装关闭注册，若需自助开户应在部署时选 SaaS 并控制网络访问。
2. Settings → 部署地址与模型同步，选择可信 API Base URL，设置周期 60–604800 秒。核对最近和下次时间。Models 手动刷新，个人用户也可在连接页刷新。失败保留快照，约 5 分钟后重试。更新前后对比版本和可用模式。
3. 「写入与权限」依次检查总开关、工作区和用户启停、生成授权、Playground 与 API 渠道、模型范围、Key 有效期、日月预算和并发。任一层拒绝都会阻止相应写入。空模型列表拒绝全部。预算留空不限，0 不分配。UTC 日/月按入队预留，Mock 每任务计 1。并发取各层最低上限。详见[权限说明](WRITE_CONTROL.md)。
4. 关闭总开关并等待生效，旧报价及未送出的队列不能再用。已提交任务继续查询与下载。查看 Logs 中的变更记录。仅在核实上游事实后处理待复核任务。重启不会清除数据库中的开关。

## 常见问题

| 现象 | 先检查 |
|---|---|
| 401 | 是否填入完整 Gateway Key，是否过期、撤销或账号停用 |
| 403 / 404 | 模型是否存在于本工作区，渠道、授权和 Key 范围是否允许 |
| 409 | 重新读版本，检查幂等请求是否被改动，避免重复提交 |
| 413 / 422 | 校验返回 422 MODEL_UNAVAILABLE 时先查模型权限。其他错误再核对素材大小、模式、必填参数、版本及是否为兼容模型 |
| 429 | 暂停请求，核对请求速率、用量和队列 |
| 登录后又返回登录页 | 检查 HTTPS、跨域 Cookie、浏览器第三方 Cookie 策略和反代路径 |
| 文件打不开 | 重新读取任务，检查签名期限、文件留存及外部 API 地址 |
