# 部署、备份与恢复

## 0.5 快速启动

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
- [SaaS 分离示例](../deploy/saas.env.example) 启用自助注册，每人独立工作区并自行绑定官方账号。前端域名指向 Web 端口，API 域名指向 API 端口。[入口示例](../deploy/edge.example.conf) 在已有 TLS 服务器中剥离 /gateway/ 前缀。不要让入口回显未知 Host，清除不可信转发头，禁止记录带签名的查询串。入口须对登录、注册和上传限速，预留长请求超时。项目本身不申请域名、证书或开放公网端口。
- 单域部署可将整个站点反向代理到本机 Web 端口，设置 PUBLIC_WEB_URL，省略 PUBLIC_API_URL 时沿用 Web 地址。Web 下 /docs 是控制台文档，/swagger 是 Swagger，/openapi.json 是机器可读定义。直连 API 时 /docs 也可查看 Swagger。Swagger 前端默认依赖外部静态资源，完全离线时可读取 OpenAPI JSON。
- PUBLIC_API_URL 是默认对外地址，不包含 /v1，可以带反代路径。API_BASE_ALLOWLIST 追加逗号分隔的受信任完整地址。管理员在 Settings → 部署地址与模型同步中切换。仅接受预配置的地址，拒绝账号密码、查询串、片段、路径穿越及通配域名。远程前端不得配置回环 API。若已保存地址被运维移出可信列表，改用当前默认值。变更信任范围需要重新部署，列表内切换、修改周期无需重启。
- UI_API_URL 是浏览器实际访问的固定 API 入口，Docker Web 在启动时生成 /runtime.js。留空走同源代理。独立静态托管时在前端根路径放置 runtime.js，内容可为 `window.LUMINA_API="https://api.example.org/gateway";`。这个地址必须是运维信任的服务，不能来自 URL 参数。修改文档地址不会自动把现有登录凭证发送到另一域名。前端站点部署于域名根路径。CORS_ORIGINS 只添加受信任的精确源。跨站 Cookie 需 HTTPS、COOKIE_SECURE=true 和 COOKIE_SAMESITE=none，浏览器仍可能阻止第三方 Cookie，优先同站域名。远程配置禁用本机开发弱密码和浏览器回调。
- 数据库、缓存、媒体和官方凭证各使用独立卷。分离运行 API 和 Worker 时所有进程必须共享同一个实例的数据库、Redis、媒体存储和 SECRET。当前单机 Compose 不负责多机复制、高可用、SaaS 支付或跨地区合规。
- Live 使用新的 STACK_PROJECT 与 STACK_MODE=lumina，重新执行 init 和 up。镜像须能下载并核验官方 CLI 与 Skill 1.0.3、支持目标 Linux 架构。远程用户通过 HTTPS 在「Lumina 账号」手动绑定个人官方 Key，不能复用本机 CLI 的浏览器授权。初装无管理员凭证时可先进入控制台绑定。保留 LIVE_WRITES=0，实际写入由 [持久化总开关](WRITE_CONTROL.md) 管理。请勿将 Mac 私有数据复制进镜像。

### 一键部署的升级与恢复

保留同一 STACK_PROJECT、STACK_MODE、源码目录与实例 .env。先关闭生成写入并等待在途任务结束。将实例目录及 SECRET 加密备份，暂停应用写入，并保存数据库、媒体和凭证卷。下面以 Mock 为例，按实例替换变量。

```bash
export STACK_PROJECT=lumina-private STACK_MODE=mock
export GATEWAY_ENV_FILE=".local/stacks/$STACK_PROJECT/.env"
stack_compose() { docker compose --env-file "$GATEWAY_ENV_FILE" -p "$STACK_PROJECT" --profile "$STACK_MODE" "$@"; }
umask 077
backup=".local/backup/$STACK_PROJECT-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$backup"
stack_compose stop web dispatch submit poll asset "api-$STACK_MODE"
stack_compose exec -T postgres pg_dump -Fc -U lumina lumina > "$backup/db.dump"
stack_compose exec -T postgres pg_restore --list < "$backup/db.dump" > "$backup/contents"
stack_compose run --rm -T --no-deps --entrypoint tar "api-$STACK_MODE" -czf - /gateway/.local /opt/cli/.byteartist-cli/credentials > "$backup/private.tgz"
# 核验备份后更新源码，保留实例配置，再启动
bash scripts/stack.sh up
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
