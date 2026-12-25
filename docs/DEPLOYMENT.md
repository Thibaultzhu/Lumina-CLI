# Lumina 独立部署手册

**简体中文** · [English](en/DEPLOYMENT.md)

本手册从空目录开始。已有服务请先看「重跑、升级和恢复」。使用方法见[用户手册](USER_MANUAL.md)，需要 AI 帮忙时复制[部署提示词](DEPLOYMENT_PROMPT.md)。

## 第一步　准备环境

- 使用自己有管理权限的 Mac 或 Linux 单机。安装 Git、Make、Bash、Python 3.9+、curl、Docker Engine 与 Compose 插件 2.20+。Mac 可使用 Docker Desktop，打开后等引擎就绪。Linux 请让管理员配置本机 Docker 访问权限。向导在宿主机运行，使用本机 Unix 套接字，不能操作远程 Docker 主机。
- 镜像构建需要 Docker Hub、Debian、npm 和 PyPI。Live 还要访问 BytePlus 发行源并通过 CLI 版本检查。无需在宿主安装 Node 或 Python 项目依赖。确认有足够磁盘，笔记本休眠会中断服务。
- 先检查工具。最后一项若提示无法连接，先启动 Docker，勿跳过。私有仓库需提前通过 GitHub 完成授权，不要在下载地址中插入令牌。

```bash
git --version
make --version
bash --version
python3 --version
curl --version
docker compose version
docker info --format '{{.ServerVersion}}'
```

## 第二步　取得源码并启动

全新安装执行以下命令。已有源码直接进入包含 Makefile 的目录，执行最后一行。含空格的本地目录名请加双引号。安装过程中无需手改 .env。

```bash
git clone https://github.com/Thibaultzhu/Lumina-CLI.git
cd Lumina-CLI
make install
```

安装向导默认跟随系统语言。在任意输入提示处单独输入 `/zh`、`/en` 或 `/auto` 并回车，可切换语言并重新显示当前问题。也可直接运行 `LUMINA_LANG=zh make install` 或 `LUMINA_LANG=en make install`。自动识别依次读取 LC_ALL、LC_MESSAGES、LANG。三者均未设置时，在 Mac 上尝试读取系统首选语言。中文环境使用简体中文，其他环境使用英文。切换只影响本次向导，不修改部署配置或浏览器偏好。确认词始终为 `y`、`LAN` 或 `PUBLIC`，切换语言不代表同意启动。

如果只缺 Make，可以直接执行 `python3 scripts/install.py`。默认回车选择括号内的选项，最后一步必须输入确认词。首次构建可能需要几分钟。

| 按顺序回答 | 第一次建议 | 含义 |
|---|---|---|
| 实例名后缀 | demo | 对应 lumina-demo，建议每个用途单独取名 |
| 运行模式 | 1 | 1 Mock，2 Live。新 Live 库初始禁止写入 |
| 注册策略 | 1 | 1 私有，初装仅管理员。2 SaaS，允许客户自助注册及个人绑定 |
| 入口类型 | 1 | 1 本机，2 内网，3 独立公网域名，4 已有 HTTPS 代理，5 本地 HTTPS 演练 |
| 访问端口 | 8080 | 端口冲突时按提示改选 1024–65535 中的空闲端口 |
| 最终确认 | y | 先核对回显，内网需 LAN，公网需 PUBLIC，回车取消 |

**照做示例**　在全新目录依次输入 demo、1、1、1、8080、y，每项按回车。若 8080 已占用，先另选端口。看到「入口、就绪探针及 OpenAPI 地址验证通过」后，浏览器访问终端打印的控制台地址。只有选择本机和 8080 时才是 http://127.0.0.1:8080 。如要演练客户注册，把注册策略选 2。

向导自动生成实例密钥、数据库和缓存密码、Web/API 端口、可信 URL、Cookie 和跨域配置，按需生成 Caddy 反代或 Nginx 片段。Compose 校验后构建镜像、创建独立卷、迁移数据库、初始化管理员并等待各服务。不会修改系统 hosts、信任库、DNS、云防火墙或已有代理。

## 第三步　按访问范围配置入口

### 1 本机

Web 仅映射回环地址，API 走相同站点。适合个人体验和手册练习。其他电脑无法访问这台主机的回环地址。不要把此地址作为远程 API 地址。

### 2 可信内网

只允许 Mock。向导列出检测到的候选 IPv4，选择客户可达的本机私网地址。多网卡时避开 Docker 虚拟网卡和无关 VPN，检测失败可手填实际已分配地址。选端口后确认 LAN，仅在选定地址映射 HTTP 入口。防火墙应只允许受信网段。HTTP 不加密，仅用测试账号，禁止公网端口转发。需要真实绑定的内网请使用选项 4 和受信任 TLS。

### 3 自动 HTTPS

1. 先取得域名和 DNS 管理权限，确认允许发布服务及申请正式证书。推荐先做选项 5。正式站点应配置注册防护、限速、监控、备份和访问控制。自动 Caddy 模式不会替你完成这些业务安全策略。
2. 在 DNS 服务商为前端创建 A 记录，分离部署再为 API 创建一条。两个域名都指向同一公网 IPv4。自动模式要求本机解析结果只含该地址。多地址、AAAA、CDN 或负载均衡请改用已有代理模式。等待解析生效，可运行 `python3 -c 'import socket; print(socket.getaddrinfo("app.example.org",443))'`，示例域名须换成自己的。
3. 服务器及云安全组允许 TCP 80、443 入站，两端口未被占用。NAT 下须把两端口转发至同一台服务器。若运营商共享地址且无法入站，需要可入站的服务器或已有入口。数据库和缓存不向宿主开放。
4. 选 3，核对网卡。仅输入 y 才向 api.ipify.org 查询出口 IP，该服务能看到请求来源。出口与网卡不同提示可能存在 NAT，不能证明外网可达。可直接手填**入口** IPv4。输入小写域名，不含协议、路径、端口。API 同域回车，分离部署填写第二个域名。示例前端 app.example.org、API api.example.org 仅说明格式。
5. DNS 不匹配可修复后输入 r 重查或 q 退出。输入 PUBLIC 才授权此次启动在所有 IPv4 接口映射两端口并由 Caddy 申请证书。未经授权不要输入。Caddy 持续运行期间管理证书和续期，必须持久保留 edge_data 和 edge_config 卷并保持域名和入站条件。参阅 [Caddy 自动 HTTPS](https://caddyserver.com/docs/automatic-https)。
6. 向导经本机回环、目标主机名和系统信任链验证 HTTPS。即使成功，也要从另一网络打开站点和 /ready 核实路由。公共 DNS、外部连通及真实证书续期不能由本机检查证明。Caddy 重启策略可能在 Docker 重启后恢复发布，需暂停时显式 stop。

### 4 已有 HTTPS 反向代理

选择 4，输入完整前端地址如 `https://app.example.org`。前端必须在根路径。API 同域直接回车，或输入 `https://api.example.org/gateway`。API 地址不加 /v1。前后端优先同站，跨站 Cookie 即使启用 Secure 与 SameSite=None 也可能被浏览器拦截。

向导仅映射宿主回环端口，生成 `.local/stacks/lumina-demo/nginx.locations`。先由代理管理员检查每段注释，将对应 location 合并到同机既有 TLS server，不能直接覆盖整个配置文件。保留原证书和续期机制。先备份并执行 `nginx -t`，经批准后按原运维方式重载。不同主机或容器中的代理无法直接连接宿主回环地址，需另行安排受保护的上游通道。代理未就绪时安装会报告入口失败，容器和配置已保留，完成代理后同名重跑。

前缀由代理剥离一次。客户端、Swagger、动态文档和签名下载均使用带前缀的外部 API。向导只信任选定的 API 地址，不按 Host 或转发头生成链接。已有代理要拒绝未知域名，清除伪造转发头，关闭带查询参数的日志，留出上传大小和长请求超时。已有代理的 DNS 未就绪会警告，最终仍须通过入口检查。

### 5 本地 HTTPS 演练

选择新后缀 rehearsal、1、2、5、8443、y。默认使用 lumina.test 和 api.lumina.test，Caddy 在容器内使用[内部 CA](https://caddyserver.com/docs/caddyfile/directives/tls)，只映射回环 TLS 端口。系统不会信任该证书，浏览器未必能直接打开。使用终端打印的 curl 命令，无需关闭证书检查，示例如下。

```bash
curl -q --noproxy "*" --cacert .local/stacks/lumina-rehearsal/root.crt --resolve api.lumina.test:8443:127.0.0.1 https://api.lumina.test:8443/ready
```

**要在浏览器里打开演练站点**，普通浏览器直接访问 .test 会遇到域名和信任问题。可选装 Google Chrome、Node.js 22 和 npm，在项目根目录执行以下命令。只支持方式 5 的 Mock 实例。示例后缀 rehearsal 需换成你安装时输入的后缀。npm ci 仅在全新克隆或可以重新安装前端依赖时执行。

```bash
npm --prefix frontend ci --no-audit --no-fund
node frontend/acceptance.mjs rehearsal --open
```

脚本用实例根证书验证两个域名的 TLS 连接，再将这两个公钥和回环映射限定在隔离 Chrome 进程。窗口仅用于此演练，不复用日常浏览器的 Cookie。不自动填密码或发起生成。关闭窗口退出。外部 CDN 资源可能不可用。若没有 Node 和 Chrome，可以改用入口 1 的独立 Mock 实例练习网页版，入口 5 仍可用上面的 curl 检查。

**可选客户验收** 需要专用、开放注册的方式 5 Mock 实例和上面的前端依赖。仅在批准创建模拟账号、临时 Key、视频和图片任务后选择以下一条。不要在正在提供服务的实例执行。

```bash
node frontend/acceptance.mjs rehearsal --mock
# 另获准停机并重启同一实例时，改用下面一条
node frontend/acceptance.mjs rehearsal --mock-restart
```

成功显示 PASS isolated Mock。验证管理员登录、个人注册绑定、重新登录、模型与密钥范围、三种语言示例地址、音频校验、视频和图片任务、跨工作区拒绝及签名下载。重启版在下载后停止并同名复用，重新读取原任务，再登录并撤销 Key。账号与任务作为验收记录留在独立卷内。若中断，检查临时密钥撤销状态并停止专用实例。首次启动前不要抢先运行 curl，应等到打印验证命令和证书路径。

可另测签名 MP4 的 Python 脚本。新克隆没有 .venv，若已有项目环境请勿覆盖。以下仅用于专用 Mock 测试，创建一个视频任务并撤销测试 Key。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install httpx
.venv/bin/python scripts/check-install.py rehearsal
```

普通部署无需以上可选工具。仅验证健康时无需创建任何账号、Key 或任务。

## 第四步　登录和验收

- 账号 admin。初始随机密码保存在 `.local/stacks/lumina-demo/admin`，将 demo 替换为后缀。在私密环境用本机工具读取。Mac 可用 `pbcopy < .local/stacks/lumina-demo/admin`，粘贴后用 `printf '' | pbcopy` 清空。不要把密码发给 AI 或客户。
- 打开控制台、/docs，API 地址后追加 /health、/ready、/swagger、/openapi.json。健康应返回成功，servers 第一项应为实际 API 地址。模型调用示例不得出现无关回环地址。用[使用手册](USER_MANUAL.md)执行仅校验练习。真实环境不要用生成任务做探活。
- Live 另选不同后缀和模式 2。远程通过受信 HTTPS 手动绑定各自的官方 Key。本机 CLI 浏览器授权不能直接移植。进入「写入与权限」核实开关，重跑沿用数据库状态。没有明确授权不得上传、估算或生成。
- 以下示例用于默认 demo，Live 将 STACK_MODE 改为 lumina。stop 停止整个指定实例，保留卷和配置。仅在确定需要停机时使用。

```bash
export STACK_PROJECT=lumina-demo STACK_MODE=mock
bash scripts/stack.sh ps
# 如需停机才执行下一行
bash scripts/stack.sh stop
```

## 重跑、升级和恢复

1. 普通重跑使用 `make install`，输入同一后缀，核对入口和授权后选择 1 复用镜像。不要删除实例目录。向导拒绝接管未知实例、配置不一致的实例或已初始化但缺卷的实例。若首次失败尚无管理员文件，会重新构建。需要改变域名或模式时用新后缀并规划迁移，新实例不会自动带入原数据。
2. 升级前记录 `git rev-parse HEAD`，检查 `git status --short`。有未提交改动先保护，不要强制重置。关闭写入，等任务完成，记录未知提交并停止外部访问。按下方「备份命令」备份数据库和媒体。向导实例另需加密保存整个实例目录，含密钥、清单和反代配置。使用 Caddy 时先停止 edge 再备份证书卷，保护其私钥。缓存中的会话无需迁移。
3. 核验备份后停止旧实例，使用审核过的版本或在干净 main 执行 `git pull --ff-only origin main`，运行 `make install`，同名选择 2 重建。升级后核对健康、登录、模型、历史记录及下载，再决定是否恢复写入。
4. 回滚先停止新版本，保留现场。用旧提交的独立源码目录和隔离 Docker 环境恢复同名实例目录及卷快照。禁止让复制的公网反代和 Worker 自动启动。数据库逻辑备份应在隔离空库恢复，使用匹配的原 SECRET、媒体及凭证。在恢复前阻止外部写入和重复提交。检查迁移版本、任务和租户后再切流。迁移已生效时不能仅回退镜像。无可靠备份先联系运维，勿删卷或执行破坏性 downgrade。

### 常见故障

| 提示 | 处理 |
|---|---|
| Docker 或 curl 不可用 | 检查依赖、引擎状态、Unix 套接字权限及当前上下文 |
| 端口已占用 | 本机选新端口。80/443 已有服务时选 4。重跑冲突需先协调释放或另建实例，不要强停其他项目 |
| 构建超时或镜像缺失 | 检查镜像仓库、代理、凭证助手和磁盘，修复后同名重建 |
| DNS 不一致 | 核对 A、AAAA、缓存、分流 DNS、CDN、NAT 和入站映射 |
| 证书未就绪 | 核实域名、系统时间、CAA、入站和证书机构限制。保留数据卷等待自动重试，再同名复用镜像。不要循环删卷重申 |
| 容器健康但外部失败 | 检查 runtime.js、API 前缀、证书链和反代 Host。已启动的服务可能仍在监听，若不应继续提供服务立即停该实例 |
| 配置或卷缺失 | 核实 Docker 上下文、目录权限和原备份，不要复制其他实例的 .env 或修改清单绕过保护 |

---

## 兼容方式与运维参考


### 旧版 make stack 快速启动（非向导实例）

从干净源码目录运行，需 Bash、Python 3、Docker Compose v2.20 以上和 BuildKit。构建需要访问依赖仓库。默认只在宿主机回环接口监听，不会发布到公网。

```bash
make stack
bash scripts/stack.sh ps
bash scripts/stack.sh stop
```

默认项目名为 lumina-standalone-mock。首次启动自动分配空闲端口、生成独立随机密钥、应用迁移、初始化管理员、生成 Mock 媒体，等待数据库、Redis、API、Web 与 4 个 Worker 健康。终端显示访问地址和私有密码文件位置。账号为 admin，初次密码存于 `.local/stacks/lumina-standalone-mock/admin`。仅在本机可信密码管理工具内读取，勿发到聊天或写入版本库。端口冲突时调整实例 .env 中的 API_PORT 和 WEB_PORT。宿主的同名导出变量会覆盖 Compose 插值，启动前先取消旧变量。不要跨项目、跨环境复用凭证和卷。

### SaaS 与私有部署

```bash
export STACK_PROJECT=lumina-private
export STACK_MODE=mock
bash scripts/stack.sh init
# 编辑 .local/stacks/lumina-private/.env 中的对应字段，保留随机生成的密钥和端口
bash scripts/stack.sh up
```

- [私有同域示例](../deploy/private.env.example) 关闭自助注册。初装仅管理员可登录，可按需配置独立用户。内网 HTTP 仅用于受控试验，使用带端口的私网 IPv4 地址，关闭 Secure Cookie。正式服务使用 HTTPS。
- [SaaS 分离示例](../deploy/saas.env.example) 启用自助注册，每人独立工作区并自行绑定官方账号。前端域名指向 Web 端口，API 域名指向 API 端口。[入口示例](../deploy/edge.example.conf) 在已有 TLS 服务器中剥离 /gateway/ 前缀。不要让入口回显未知 Host，清除不可信转发头，禁止记录带签名的查询串。入口须对登录、注册和上传限速，预留长请求超时。旧版 make stack 不管理公网入口。
- 单域部署可将整个站点反向代理到本机 Web 端口，设置 PUBLIC_WEB_URL，省略 PUBLIC_API_URL 时沿用 Web 地址。Web 下 /docs 是控制台文档，/swagger 是 Swagger，/openapi.json 是机器可读定义。直连 API 时 /docs 也可查看 Swagger。Swagger 前端默认依赖外部静态资源，完全离线时可读取 OpenAPI JSON。
- PUBLIC_API_URL 是默认对外地址，不包含 /v1，可以带反代路径。API_BASE_ALLOWLIST 追加逗号分隔的受信任完整地址。管理员在 Settings → 部署地址与模型同步中切换。仅接受预配置的地址，拒绝账号密码、查询串、片段、路径穿越及通配域名。远程前端不得配置回环 API。若已保存地址被运维移出可信列表，改用当前默认值。变更信任范围需要重新部署，列表内切换、修改周期无需重启。
- UI_API_URL 是浏览器实际访问的固定 API 入口，Docker Web 在启动时生成 /runtime.js。留空走同源代理。独立静态托管时在前端根路径放置 runtime.js，内容可为 `window.LUMINA_API="https://api.example.org/gateway";`。这个地址必须是运维信任的服务，不能来自 URL 参数。修改文档地址不会自动把现有登录凭证发送到另一域名。前端站点部署于域名根路径。CORS_ORIGINS 只添加受信任的精确源。跨站 Cookie 需 HTTPS、COOKIE_SECURE=true 和 COOKIE_SAMESITE=none，浏览器仍可能阻止第三方 Cookie，优先同站域名。远程配置禁用本机浏览器回调。
- 数据库、缓存、媒体和官方凭证各使用独立卷。分离运行 API 和 Worker 时所有进程必须共享同一个实例的数据库、Redis、媒体存储和 SECRET。当前单机 Compose 不负责多机复制、高可用、SaaS 支付或跨地区合规。
- Live 使用新的 STACK_PROJECT 与 STACK_MODE=lumina，重新执行 init 和 up。镜像须能下载并核验官方 CLI 与 Skill 1.0.3、支持目标 Linux 架构。远程用户通过 HTTPS 在「Lumina 账号」手动绑定个人官方 Key，不能复用本机 CLI 的浏览器授权。初装无管理员凭证时可先进入控制台绑定。保留 LIVE_WRITES=0，实际写入由 [持久化总开关](WRITE_CONTROL.md) 管理。请勿将 Mac 私有数据复制进镜像。

### 备份命令

保留同一 STACK_PROJECT、STACK_MODE、源码目录与实例 .env。先关闭生成写入并等待在途任务结束。将实例目录及 SECRET 加密备份，暂停应用写入，并保存数据库、媒体和凭证卷。下面以 Mock 为例，按实例替换变量。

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
# 单独保护实例文件及可选 Caddy 数据。备份含私钥，需另存加密介质
tar -czf "$backup/instance.tgz" ".local/stacks/$STACK_PROJECT"
if test -f ".local/stacks/$STACK_PROJECT/edge.yml"; then
  for volume in edge_data edge_config; do
    docker volume inspect "${STACK_PROJECT}_$volume" >/dev/null
    docker run --rm --network none -v "${STACK_PROJECT}_$volume:/snapshot:ro" --entrypoint tar caddy:2-alpine -czf - -C /snapshot . > "$backup/$volume.tgz"
  done
fi
for archive in "$backup"/*.tgz; do tar -tzf "$archive" >/dev/null; done
printf "备份已核对 %s\n" "$backup"
)
# 请检查每步结果，失败立即停止。向导实例通过 make install 重启，旧版才用 bash scripts/stack.sh up
```

检查 /ready、管理员部署设置、同步时间和旧任务下载后，按需恢复开关。不要删除卷。恢复时使用新项目和相同源码版本，在离线空库还原 pg_dump 与对应卷，恢复原 SECRET，检查工作区隔离和未决任务后再切换。不要让旧 Worker 与新数据库版本混跑。

## Mac 默认环境

用 docker-compose.infra.yml 启动 lumina-local。PG 与 Redis 均只发布在 127.0.0.1。API、Worker、调度器、Vite、官方 CLI 在 Mac 运行。scripts/services.py 在 .local/{mock,lumina} 保存 PID 和创建时间、命令，身份匹配才发送 SIGTERM。脚本保留所有数据卷。大文件清理前注意核实租户留存期。

## 数据安全

1. 避免新写入，等已提交任务结束。先保存未决任务和审计信息。若要冻结媒体，使用 `bash -c 'source scripts/common.sh; python scripts/services.py down'` 只停宿主进程。Live 命令前加 `LIVE=1`。保留 PG 运行。
2. 运行 `scripts/backup.sh` 或 `LIVE=1 scripts/backup.sh`。在 .local/backup 下输出时间戳目录、PG 自定义格式、目录清单与独立媒体 tar。备份为私有数据，须限制权限并另存加密副本。另行保护 .env 中的 SECRET。不要把上游账号凭证打包。运行时热备不能保证数据库与文件处在同一时间点。
3. 验证时始终恢复到新数据库。将 BACKUP 设为上一条命令输出的目录，确保目标库名尚不存在。不要在主库上执行清理。

```bash
export BACKUP=".local/backup/替换为备份目录名"
docker compose -f docker-compose.infra.yml exec -T postgres createdb -U lumina lumina_restore_check
docker compose -f docker-compose.infra.yml exec -T postgres pg_restore -x -O -U lumina -d lumina_restore_check --exit-on-error < "$BACKUP/database.dump"
docker compose -f docker-compose.infra.yml exec -T postgres psql -U lumina -d lumina_restore_check -c 'select * from alembic_version'
tar -tzf "$BACKUP/media.tgz"
```

4. 在新的空目录解压媒体。核对数量、权限、对象名、任务及当前 CLI 授权。先在隔离环境验证恢复，禁用所有自动提交，核对恢复点之后已发生的外部生成，再计划切换。避免恢复已失效的 Redis 会话。保留旧库和旧媒体，切换需要显式批准。
5. Alembic 初始迁移 001 的 downgrade 会删业务表，仅能在明确批准的空测试库使用。回退生产或本机数据请选择备份恢复和匹配的代码。后续迁移先在克隆库演练。

## Linux 全栈手动部署（与一键实例分开）

Docker Compose v2、Docker BuildKit，使用独立机器目录和全新密钥。只复制 Git 可见的源文件，绝对不要拷贝 macOS 的 .local、.env、虚拟环境或活动 CLI。镜像内节点构建前端，非 root Nginx 服务静态资源，独立 Python API、dispatcher、submit、poll 和 asset 容器。Postgres、Redis 无主机映射。宿主 API 与 Web 仅回环发布，容器内部才监听所有接口。通过运行时环境与独立 Linux 卷保存秘密。

在空目录复制项目代码后运行 `python3 scripts/init-env.py`。检查 .env 权限和端口。每个 profile 使用独立 project 名，避免复用存储。勿同时选中两个 profile。镜像构建需要网络可达 Docker Hub、Debian、npm、PyPI；真实镜像还需要 BytePlus 发行源。

```bash
export STACK_MODE=mock
docker compose -p lumina-linux-mock --profile mock config -q
docker compose -p lumina-linux-mock --profile mock up -d --build
docker compose -p lumina-linux-mock --profile mock ps
curl -fsS http://127.0.0.1:8000/ready
# 在受控终端写入私有文件，读取首次密码
umask 077
mkdir -p .local
docker compose -p lumina-linux-mock --profile mock exec -T api-mock cat .local/admin-mock > .local/linux-mock-password
docker compose -p lumina-linux-mock --profile mock stop
```

Linux Live 在单独的工作目录运行。**同时**设置 STACK_MODE 和对应 profile。镜像内按照目标平台运行受版本约束的官方安装器，执行 CLI 版本核对。认证用交互终端和官方 copy-key，密钥不通过构建参数传递。确保终端无审计录屏，执行命令的系统用户可信。命令参数仍可能被同机高权限进程读取。

```bash
export STACK_MODE=lumina
docker compose -p lumina-linux-live --profile lumina config -q
docker compose -p lumina-linux-live --profile lumina build
docker compose -p lumina-linux-live --profile lumina run --rm --no-deps api-lumina auth
docker compose -p lumina-linux-live --profile lumina up -d
docker compose -p lumina-linux-live --profile lumina stop
```

没有为 Linux 复用 Mac 授权。不得在未授权的机器执行真实生成。更新镜像先备份并锁定版本，重新执行契约测试。未来迁往 ECS 还需安全组、受限出口、TLS、密钥托管、验证存储合规、限额和公开分发权。

## 监控

/health 检查进程，/ready 依赖 PG、Redis 与四类 Worker 心跳。上游状态单列，不把数据库在线等同于账号健康。/metrics 需要管理员会话；生产采集前另行接入受控的采集身份。deploy/alerts.yml 是 Prometheus 规则配置，未启动告警服务。

- RPS 使用 sum(rate(gateway_http_seconds_count[5m]))。
- P50 / P95 / P99 使用 histogram_quantile 和按 le 聚合的 gateway_http_seconds_bucket。
- gateway_tasks 按状态区分排队、活跃与人工复核；gateway_polls_total 可按时间取 rate。队列与端到端为数据库历史平均值。
- 观察 gateway_cli_processes、gateway_throttled_total、gateway_download_failures_total、gateway_provider_ready、gateway_success_ratio。重启后本进程 HTTP 计数会重置。
