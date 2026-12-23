# 工程选择
- 现有 PostgreSQL / Redis 占用默认端口，独立 Compose 名、卷和回环 15432/16379。磁盘约 22 GiB，复用已有镜像，限制媒体，暂不启用 MinIO。
- 直接使用 Redis 队列和 PG outbox，省去 Celery 重试语义与外部提交不确定性的冲突。重复消息按状态及版本丢弃。没有端到端 exactly-once 保证。
- 默认本地管理账号以随机密码初始化。禁止将本地配置、素材、日志和测试凭证加入版本控制。
- 官方稳定版由项目私有 HOME 管理。动态定义需要显式审阅，不能从静态例子推断 Seedance 参数。
- SQLAlchemy Engine 负责连接池与事务，队列查询使用 psycopg 参数化 SQL 以显式表达 PostgreSQL 行锁与租约。已使用独立真实 PG/Redis 项目做故障测试。
- 本机授权后发现 Seedance 1.0 Fast 不可估算。当前选择成功返回估算的 Seedance 2.0 Mini，单图为参考素材。通过实际动态文档和上游估算减少猜测。前端展示帧数。真实生成走一次性审批，测试不自动消费。
- 拒绝远程输入、下载重定向和未识别的工作流。签名链接在网关做短时授权，不暴露上游 URL。Mock 文件是 FFmpeg 构造的本地测试源，固定为 640×360、3 秒。I2V 测试为自制 SVG 经本机 Chrome 渲染的 PNG。
- Linux profiles 使用独立项目名和环境变量选择同名构建阶段。官方安装脚本在目标 Linux 内执行。Mac 和 Linux 不共享活动凭证或数据库。
