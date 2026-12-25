# 给 AI 助手的 Lumina 部署提示词

**简体中文** · [English](en/DEPLOYMENT_PROMPT.md)

先阅读[独立部署手册](DEPLOYMENT.md)，部署后参照[使用手册](USER_MANUAL.md)。在有项目和 Docker 权限的终端型 AI 助手中使用。复制「主提示词」，将参数表中选好的值放在开头，再按需追加场景或排障提示词。无需提供密码和 Key。

## 参数表

| 占位符 | 填写方法 | 安全默认值 |
|---|---|---|
| PROJECT_DIR | 包含 Makefile 的源码目录，有空格须正确引用 | 当前目录 |
| INSTANCE | 后缀，1–31 位，首位小写字母或数字，后续允许短横线 | demo |
| PROVIDER | 1 Mock，2 Live | 1 |
| REGISTRATION | 1 私有关闭自助注册，2 SaaS 开放注册 | 1 |
| ENTRY | 1 本机，2 内网 HTTP，3 自动公网 HTTPS，4 已有代理，5 本地证书演练 | 1 |
| PORT | 模式 1、2、5 的空闲端口 | 8080，演练 8443 |
| ADDRESS | 内网选择已分配网卡 IPv4，公网需核实入站 IPv4 | 不适用 |
| WEB / API | 模式 3 写裸域名，模式 4 写 HTTPS 完整地址，API 同域可留空 | 自动 |
| OUTBOUND_IP_LOOKUP | 是否同意向 api.ipify.org 查询出口 | 否 |
| AUTHORIZATION | 逐项说明机器、允许的动作、范围和有效时间 | 仅本机 Mock |
| EXISTING | 已有实例如何处理 | 只读检查，确认后才重跑 |
| ACCEPTANCE | 验收边界 | 仅健康、文档和本地校验，不提交任务 |

### 填写示例

```text
PROJECT_DIR=当前目录
INSTANCE=first-demo
PROVIDER=1
REGISTRATION=1
ENTRY=1
PORT=8080
ADDRESS=不适用
WEB=自动
API=自动
OUTBOUND_IP_LOOKUP=否
AUTHORIZATION=仅本次在本机新建回环 Mock 实例并启动，不准公网开放
EXISTING=如已存在则报告，不覆盖
ACCEPTANCE=检查健康和 OpenAPI，无密钥则跳过需认证的步骤
```

## 主提示词

```text
请在上方参数指定的机器实际完成 Lumina API Gateway 部署和验证。未填项按安全默认值处理。不要只提供计划。按以下顺序执行。

一、阅读和检查
进入 PROJECT_DIR，先读 AGENTS.md、README.md、docs/DEPLOYMENT.md、docs/USER_MANUAL.md、docs/KNOWN_LIMITATIONS.md、Makefile、scripts/install.py、scripts/stack.sh 及 docker-compose.yml。检查 git status、仓库来源和提交，保留本地改动。若缺源码，只从用户确认的仓库克隆到空目录。检查 Python 3.9+、Bash、Git、Make、curl、Docker Engine、Compose 2.20+、磁盘、当前 Docker 上下文及端口。仅使用目标机器本地 Docker。缺少管理员权限或私有仓库授权时说明具体缺口，不索要明文凭证。

二、确认边界
实例名为 lumina- 加 INSTANCE。先核对同名目录、容器、卷、网络及是否已有代理。不要接管其他实例，不修改项目根 .env，不读出任何明文秘密。配置只用 docker compose config -q 检查。不要输出密码、令牌、签名地址、原始请求、敏感日志或客户素材。不复制本机 CLI 授权。默认禁止任何真实上传、预估、提交、写入测试和真实并发，也不修改数据库中的 Live 开关。
外网开放、修改 DNS、正式证书、内网发布、启用远程自助注册、修改已有代理、安装系统信任、停机、升级或破坏性操作都先核实明确授权。未授权时不输入 PUBLIC 或 LAN，不改安全组，不用替代命令绕过。已启动项目可能继续自动续期或处理旧任务，先核对影响。默认不查询外部出口 IP。不要在未授权的情况下以另一种入口代替原目标发布。

三、执行
运行 LUMINA_LANG=zh make install，必要时可在任意提示处输入 /zh 切回中文。语言切换不代表授权。按参数逐项交互，看到确认摘要时核对实例名、模式、注册、URL 和授权。优先使用新后缀。本机或本地演练符合授权才输入 y。遇到已存在实例按 EXISTING 执行，不删除数据或重建密钥。重跑默认复用镜像。若 DNS 不一致，报告缺失条件，用户修复后 r 重查。已有代理模式只生成并说明 nginx.locations，未经批准不应用。遇到失败先检查实例状态及配置是否已保存，再同名重试，不批量重置环境。

四、验证
使用目标 STACK_PROJECT 和 STACK_MODE 调用 bash scripts/stack.sh ps。核对 web、数据库、Redis、API、dispatch、submit、poll、asset，按模式检查 edge。读取 /health、/ready、/runtime.js、/swagger 和 /openapi.json。检查实际 API Base URL、路径前缀、模型示例、CORS 和 Cookie，远程链接不得回指用户本机。演练模式用向导打印的 --resolve 与 --cacert，不使用 -k。仅在已有授权和安全凭证通道下访问 /v1/models、动态模型文档和 POST /v1/generations/validate，确认 valid=true 且 submitted=false。不要擅自创建密钥和任务。缺少凭证则列为未测。检查现有结果时不要显示完整签名 URL。
区分容器健康、反代可达、外网可达、官方账号同步和真实生成。没有独立外网证据不能写外网成功。没有真实授权不得生成来证明成功。

五、交付
报告源码版本、实例名、Mock 或 Live、注册状态、入口和 API 地址、管理员用户名和密码文件位置（仅路径）、逐项验证结果、是否有端口对外监听、需用户完成的 DNS 或授权、未验证项、停止和重跑方法。标明 PASSED、FAILED、BLOCKED、NOT RUN。说明是否发起任何真实上传、预估或生成。失败也报告残留服务和数据状态，禁止执行 down -v、删卷、覆盖配置或强推。
```

## 分场景追加提示词

### 个人体验和团队演示

```text
首次个人体验选 PROVIDER=1、REGISTRATION=1、ENTRY=1。只在回环启动。若需要演示用户注册，另起新实例并选 REGISTRATION=2，仍只监听回环。不要打开真实绑定页面。指导我从控制台访问 Playground 及 API Keys，不要求我提供密钥给你。
```

### 内网与多网卡

```text
选择 ENTRY=2，仅用 Mock。先列出候选网卡类型，排除无关 VPN 和容器网段，确认 ADDRESS 为本机已分配的私网 IPv4，确认可信网段和 LAN 发布授权。只绑定选定地址，禁止向公网转发。若需个人官方 Key 或远程真实使用，停止明文部署并说明 HTTPS 前置条件。
```

### 独立域名与 SaaS

```text
准备 ENTRY=3，示例 WEB=app.example.org、API=api.example.org。示例不可直接部署。先核实真实域名所有权、前端和 API 的 A/AAAA、NAT、防火墙及 TCP 80/443。仅在我确认的范围内配置。若要自助注册，单独确认 REGISTRATION=2。逐项列出将公开的端口、域名及正式证书操作，缺授权先停。不要修改 DNS 或现有代理。成功后检查 Caddy 持久卷，列出续期条件和外网复核方法。
```

### 已有反代及路径前缀

```text
ENTRY=4，示例 WEB=https://app.example.org、API=https://api.example.org/gateway。核对真实地址。生成片段后说明放入哪个 TLS server，保留原证书、续期、访问控制和限流。仅在明确授权后先备份、测试语法，再按原方式重载。核查 /gateway/openapi.json 和 /gateway/ready，避免二次添加前缀。代理尚未配置时报告内部健康及外部待完成。
```

### 新客户完整验收（仅限明确批准的独立 Mock）

```text
完整验收必须在独立的新克隆和新实例执行。先确认能读取目标仓库，私有副本需事先获得授权，记录远端 main 的 SHA、系统和工具版本、工作树状态，保留首次安装结果。不要复用其他实例的配置、数据、密钥、虚拟环境或浏览器会话。允许使用本机 Docker 引擎和公共镜像缓存，说明是否完全冷启动。
选择 ENTRY=5、PROVIDER=1、REGISTRATION=2 和独立后缀。按部署手册第 5 种入口验证证书与回环端口。等安装完成再读取证书路径。检查 Node.js 22、npm 和 Google Chrome，在全新目录执行 npm --prefix frontend ci --no-audit --no-fund。需要人工体验可用 node frontend/acceptance.mjs rehearsal --open，替换为实际后缀。
只有用户明确允许创建模拟账号、临时 Key 及模拟任务时，才执行 node frontend/acceptance.mjs rehearsal --mock。若同时批准停止及重启本测试实例，用 --mock-restart 替换 --mock。核对权限拒绝、任务下载、撤销状态和重启持久化。若未获准，停在无消耗检查，报告未测。遇到错误记录阶段，禁止输出密码、Key 和签名链接。记录测试账号及任务保留情况，按授权停止测试实例，保留卷。不得用此流程操作 Live。分别报告本机模拟、真实 Linux、正式证书及官方验证的范围。
```

### 本地 HTTPS 演练

```text
ENTRY=5，INSTANCE=rehearsal，PROVIDER=1，PORT=8443。只用 .test 域名和容器内部 CA。检查 edge 仅映射回环。用 --cacert 和 --resolve 验证两个主机名，不安装证书到系统，不访问正式 ACME。不执行会创建任务的集成脚本，除非另有专用 Mock 测试授权。
```

## 失败排查与恢复提示词

**启动中断、端口占用**

```text
只读定位本实例失败阶段，检查 Docker、磁盘、镜像来源和端口归属。不要打印未脱敏日志。确认是否已有 install.json、管理员文件、卷和运行中服务。若尚未保存，建议可用端口；若已保存，优先协调释放冲突后同名复用。禁止杀死无关进程。重试后重新核对入口和健康。
```

**DNS、证书或 Cookie 异常**

```text
区分本机 DNS、外网 DNS、NAT 回流、入站防火墙、CAA、证书链和反代路由。检查证书主机名、到期时间、Caddy 数据卷及现有代理续期归属。核对 Secure、SameSite、Origin 和 runtime.js。不要关闭校验、删除 CA 卷或反复请求正式证书。若入口已监听但未验收，说明风险并征求停机授权。
```

**升级、备份与回滚**

```text
先记录当前提交、镜像、迁移版本、开关状态和未结任务。只读确认备份覆盖配置、数据库、素材、凭证与证书卷。升级或停机前说明影响并核对授权。备份必须限制权限并加密另存。先在隔离环境恢复到空库，禁止外部提交、真实授权复用或启动公网边缘服务。验证备份可读、版本匹配和数据完整性。若缺原 SECRET 或卷，请暂停并报告。不得覆盖原数据库。经批准后再切换并记录回退路径。
```
