# Mac 设置与排错

## 空 Mac
1. 安装 Xcode Command Line Tools（`xcode-select --install`），按 [Homebrew](https://brew.sh/) 页面安装并按提示设置 PATH。运行 `brew install uv node@22 ffmpeg`，在当前终端运行 `export PATH="$(brew --prefix node@22)/bin:$PATH"`。uv 可自动安装 Python 3.12，或运行 `uv python install 3.12`。不要修改系统 Python。
2. 运行 `uname -m`，按芯片选择 [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) 对应 Mac 版本，启动并等待 `docker info` 成功。E2E 使用本机 Google Chrome。没有 Chrome 时，setup 完成后在 frontend 执行 `npx playwright install chromium`，回到根目录用 `BROWSER=chromium make e2e`。浏览器需支持 H.264。
3. 运行 README 的首次启动步骤。无需手工复制 .env.example。脚本仅在 .env 不存在时生成随机值，不覆盖已有设置。在已有文件中设置非空长随机值，保证权限 0600。不要用来自他人的 .env，启动脚本将其作为受信任的 shell 配置。
4. 首次启动默认查找 3000、8000、15432、16379，冲突则在 .env 记录替代端口。Live 的 13001、18001 在 scripts/common.sh 中指定。两套服务共用独立的项目 PG、Redis 容器，分别使用 lumina、lumina_live 和 Redis DB 0、1。始终将 .env 的 MODE 保持为 mock，用 make live 启动第二套环境。指定其他端口后应同时调整测试配置。
5. 创建普通账号使用 `bash -c 'source scripts/common.sh; python -m app.registry analyst demo-team'`。终端隐藏输入至少 12 位密码。指定 local 加入本机管理工作区，其他名称建立独立模拟租户。同一租户内共享任务及资产。Live 只接受 local。无需管理权限即可用普通账号查看本租户任务。

## 常见问题

| 现象 | 处理 |
|---|---|
| Docker 不可达 | 检查 Docker Desktop 和当前 context，重新执行 make dev。不要删除卷。 |
| 启动时端口占用 | 先用 make doctor 查占用。只修改自己的配置。改 PG / Redis 映射需重新运行 make dev。 |
| 登录失败 | 使用 127.0.0.1、对应模式的 admin 文件，检查是否有多余空格。8 小时过期后刷新并重新登录。 |
| 任务一直排队 | 查 /ready、对应目录的 dispatch.log、submit.log、poll.log、asset.log、活跃限制与待核对任务。重启前先检查上游 ID。 |
| SUBMISSION_UNKNOWN | 由管理员核对官方任务记录。有明确同一任务 ID 时选择 Attach verified ID，否则保持待核对。只有确认关闭本地记录时使用 Close after review。 |
| REVIEW 或 DOWNLOAD_FAILED | 恢复授权后 Resume polling。下载失败核对官方域名、DNS、磁盘、文件有效期，使用 Retry download。两者都不重新生成。 |
| RESULT_HOST_DENIED | 核实 CLI 真实结果的 HTTPS 主机后，逐个主机写入 .local/hosts，以逗号分隔。重启 Live 后重试下载。禁止通配符、私有地址和跳转。 |
| CLI_VERSION、ACCOUNT_CHANGED | 停止 Live。核对本地 CLI 版本与绑定的原账号，不能靠切换账号绕过限制。不要覆盖旧安装。 |
| 429 | 等待 Retry-After。受租户、Key、全局和上游独立限制，Dashboard 自刷新也计入租户限制。 |
| npm 或 CLI 的弃用警告 | npm 当前锁使用 ESLint 9，CLI 的 Node 兼容警告在 stderr。禁止将 stderr 混入 JSON。 |

截图见 [桌面](screenshots/overview.png)、[工作台](screenshots/playground.png)、[窄屏](screenshots/mobile.png)。只保存 Mock 示例。

## 复核本机交付

```bash
# 仅读取本机已有的两条 Live 任务，不调用生成
LIVE=1 bash -c 'source scripts/common.sh; python scripts/check-delivery.py'
# 以下并发脚本仅使用 Mock，新增六条测试记录
bash -c 'source scripts/common.sh; python scripts/mock-load.py'
# 基础敏感值扫描
.venv/bin/python scripts/verify-private.py
```

本次验收保留的 Live 任务指针在 .local/quote-text、.local/quote-image，只含内部 ID。文件在默认 7 天留存期内可用。READ_LIVE=1 make e2e 的回放额外要求这两条任务仍在 Playground 最近四条历史中。新机器不需要这些文件即可使用 make e2e 的 Mock 测试。
