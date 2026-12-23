# 项目协作
保留 Lumina_API_Gateway_Codex_Master_Prompt.md 与用户改动。修改前先看 git status、docs/PROGRESS.md 与已知限制。项目路径含空格，脚本引用路径要加引号。

- backend/app 放 API、领域逻辑、CLI、存储与独立 Worker；backend/alembic 只追加新迁移。frontend 为 React + Vite。fixtures 仅自制素材与 mock CLI。scripts 管理本机项目，deploy 管理容器配置。
- make doctor、make setup、make dev、make smoke、make test、make e2e、make down。Python 检查用 .venv/bin/ruff check backend。浏览器测试依赖 Chrome；先启动 Mock。故障测试必须通过 scripts/test.sh 在 lumina-spec 独立项目运行。
- 默认不发起任何 Live 写入。上传、真实生成与额外并发测试须有范围明确的授权。每次生成前按当前动态 Schema 校验、估算与确认。已知上游 ID 只轮询，不确定的提交进入人工核对。严格区分 Mock 与 Live 证据。
- 不回显或提交密码、密钥、授权链接、完整请求、签名链接、.local、.env、数据库、真实结果与私有素材。运行 .venv/bin/python scripts/verify-private.py 做本地检查。不要使用 docker compose config 的未脱敏输出，使用 config -q。
- 不覆盖全局 CLI、切换共享账号、发布到公网或清空卷。更新 docs/PROGRESS.md、TEST_REPORT.md 和 KNOWN_LIMITATIONS.md，标注 PASSED、FAILED、BLOCKED、NOT RUN。
