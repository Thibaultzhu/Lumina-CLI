# 部署、备份与恢复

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

## Linux 全栈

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
