# Lumina API Gateway

## 0.3 独立授权

迁移 003 新增 connections、workspace_models 和 visible_models 视图。注册自动分配个人租户，工作区所有者可管理自己的绑定和 Gateway Key，无法获得全局管理权限。原有管理员工作区可使用原 CLI 连接。个人工作区只可读取自己已发布的模型快照。

连接流程先建立全新临时 HOME，复制安装元数据，通过官方 login-web 或 set-api-key 授权，交叉验证 me、user current 和 auth list，读取 credits summary 和三类目录，事务发布快照及加密凭证。失败保留原连接。刷新、估算、提交和轮询均加载对应工作区的凭证。未完成任务阻止替换与解绑。

Mac 本地，浏览器 → Vite 同源代理 → FastAPI → PostgreSQL 16。数据库持有租户、账号、授权、版本、作业和事件。创建作业和 outbox 同事务。Dispatcher 按租户轮转并投递 ID 至 Redis 7。Submit、poll、asset 独立消费者用行锁、版本与过期租约确认执行权，外部 I/O 不占用行锁。队列丢失可由未确认事件重放。SUBMITTING 超时进人工核对，已知 ID 只轮询，下载单独重试。
 
默认模拟，官方命令只经隔离 HOME、固定入口和白名单。真实模式用独立数据库与个人授权，默认禁止 Live 写入。客户 Bearer 与管理员会话分离，结果仅以短时签名交付。本地文件默认私有。Linux 镜像独立安装 CLI。

## 模块与边界
- app/core.py 使用 SQLAlchemy 连接池和事务，psycopg 参数化 SQL。Alembic 001 创建 13 张业务表。接口层为 app/api.py。app/registry.py 同步版本和创建账号。app/providers.py 是统一协议、CLI transport 和两个具体实现。app/storage.py 负责本地对象与受限下载。app/jobs.py 处理调度、状态与清理。
- React 仅访问网关。Mock 与 Live 使用独立进程、数据库、Redis DB、管理员、Cookie 名和存储命名空间。一个环境只运行一个 Provider。Mock 的模型只在对应目录返回。
- Alembic 002 增加目录可见性、任务媒体类型、多个结果键和素材时长。app/catalog.py 解析视频、图片、音频 list、detail 与 Skill，以规范化定义驱动校验、参数映射、表单与 OpenAPI。只持久化必要字段，剔除试听链接和账号资料。同步前后核对账号指纹，使用数据库事务锁串行刷新。新快照与当前版本原子切换，下架条目隐藏，管理开关和密钥范围独立保留。Dispatcher 每 30 秒检查定时器，默认 6 小时刷新，失败后等待 5 分钟。后台刷新不阻塞队列循环。
- 请求记录固定版本。提交前版本或权限改变则拒绝。上游 Store ID 和任务来源地址加密保存。多文件逐一检验并按索引单独签名，首个地址继续提供 output.url。历史单文件兼容保留。Seedance 2.5 定稿只能引用同一租户成功的对应类型草稿，复查 workflow 后取得上游专用 ID。两个阶段的审批和幂等键各自独立。
- 创建事务取得短时间 advisory lock，查租户内幂等键并由唯一索引兜底。任务、首次事件、usage、审计和 outbox 同事务。Redis 只存任务 ID 与版本。Dispatcher 每约 220ms 按租户分组交错取最多 40 条到期事件，每次发出后保留记录 8 秒，未确认可再次投递。Worker 使用 FOR UPDATE SKIP LOCKED、版本比较和 150 秒租约。已领取的 outbox 由下一状态事务替换。禁止跨外部调用持有行锁。
- 提交前先持久化 SUBMITTING，确认 ID 后写 RUNNING。查询不占用常驻 CLI。轮询有退避、抖动与次数上限。可重试查询与下载默认最多三次连续失败。QUEUED 一小时后在领取时过期。超时后 REVIEW 等待处理，SUBMISSION_UNKNOWN 计入活跃上限。源文件下载失败只进入独立下载分支。
- 固定窗口原子 Redis 限流保护请求、提交、查询；CLI 使用带 TTL 的槽位。PG 锁约束活跃任务和下载数。并发配置是上限，并不代表额定速度。单机默认两个模拟 Submit Worker，Live 仅一个。没有 Celery 或额外 LLM。

## 后续扩展
新增 Provider 应实现 Protocol、Schema 快照和授权校验，补沙盒契约与真实审批测试。引入对象存储时先扩展路径型 ObjectStore 接口为流式读写，再接 S3。公开分发、Webhook、生产授权及合规清理均需单独评审。
