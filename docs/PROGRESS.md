# 实施记录 · 2026-12-23
- Phase 0 已完整读取主需求。初始目录只有需求文件，已 git init。macOS 15.6.1 arm64，16 GiB，Python 3.12.13、Node 22.23.1、Docker 28.5.2、Compose 2.40.3、ffmpeg 8.1.1。官方入口与依赖仓库可达。已读发行文档，核对包哈希。
- Phase 1 已隔离安装 Python、npm 依赖，PG16 / Redis7 健康，Alembic 001 在 lumina 和 lumina_live 成功。修正带空格目录中 Alembic 的路径切分。管理员密码独立初始化，0600。
- Phase 2 已建表、实现私有文件接口，正在实现事件调度。
- Phase 3 前置实测，用户授权完成，身份交叉核对成功，真实 Seedance 1.0 Fast 动态同步成功。未生成。
- Phase 2 本机 mock curl smoke 从 202 到成功，下载 282059 字节，完整解码。服务端口 3000/8000，额外端口 8001 已占用，Live 使用 13001/18001。修复启动前冲突检测。
- Phase 3 真实 1.0 Fast 返回 MCP_FEATURE_UNAVAILABLE，改为已核对的 Seedance 2.0 Mini。用户确认后 T2V 仅提交一次，第一次下载被空白名单拒绝，核实官方域名后仅重新下载，成功。I2V 已经授权暂存、自制图估算成功，生成待确认。
- Phase 4 十个控制台页面逻辑已连通，TypeScript 检查通过，继续样式与 E2E。
- Phase 4 完成十个实际页面，修复表单无障碍标识及错误测试歧义。拆分 React、图表和业务包。桌面与移动 Chrome 验收通过。
- Phase 5 独立 lumina-spec 真实 PG、Redis 环境。38 项通过，包括并发、重复投递、进程中断、Redis 暂停和恢复、权限、签名、SSRF。独立 Mock 并发 6/6 成功。备份和 Mock 异库恢复成功。
- Phase 6 两次 Live 授权分别获批，各提交一次，文件均到达 SUCCEEDED 并可在浏览器播放。完整重启、npm ci、迁移、smoke、三项 Playwright 回归通过。Linux Compose 两个 profile 通过 config -q，镜像验证进行中。
- Phase 6 补充回归。新增 OpenAPI 响应白名单、报价与余额边界测试、浏览器跨租户成员测试，最终 43 项 Pytest、4 项 Playwright 通过。两条真实视频经签名链接下载与原文件逐字节相同。Linux arm64 Mock 镜像构建与全链路验证通过两次，临时容器已停止。
- Phase 7 交付。README、AGENTS、API 合同、安全与部署、测试矩阵、限制及三张 Mock 截图已整理。Mac 常用环境保留在线，127.0.0.1 上 Mock 为 3000 / 8000、Live 为 13001 / 18001。未发布公网、未添加 Git 远端。未再发起真实生成。

## 0.2 多模型增量 · 2026-12-23

- PASSED 已备份 Mock 和 Live 数据及媒体，原库应用迁移 002。原任务和密钥保留，旧 Seedance Mini 与 Mock 视频请求继续走原接口。
- PASSED 官方只读 list、detail、skill 发现 30 个视频、13 个图片、2 个音频条目。35 个声音与语言列表一致。管理员手动刷新返回 ready，6 小时周期已配置。
- PASSED 接入统一目录、版本快照、模型授权、服务端校验、三类异步任务、多个签名结果、Playground、模型专用 OpenAPI 和动态示例。修复 JSONB 键顺序造成默认 ev 缺素材的问题，改用 default_mode。修复 Seedream 4.0 数字枚举与声明类型不一致的问题。
- PASSED 55 项后端测试，前端类型检查、Lint 和生产构建通过。覆盖情况见 MODEL_COVERAGE.md 和 TEST_REPORT.md。
- NOT RUN 本轮没有向 Lumina 上传、估算或生成。BLOCKED 按秒计费总额未确认，Seed Audio 保留本地校验。上游实际可用性以之后逐次授权联调为准。

## 0.3 个人授权和客户密钥 · 2026-12-23

- PASSED 已备份两套本机数据库，应用迁移 003，新增注册、个人账号绑定、浏览器授权入口、输入框旁教程、身份和额度读取、个人模型快照、Gateway Key 自助签发与撤销。
- PASSED 本机开发登录覆盖已生效，Mock 与 Live 均实测登录。新版 Live 绑定页面已在浏览器打开。原 CLI 连接与历史两条视频保留。
- PASSED 59 项后端测试，8 项 Chrome 测试，前端构建通过。真实凭证仅用于原账号的隔离只读检查。
- NOT RUN 新的真实绑定、真实生成、上传、公网部署。官方免交互签发无已确认接口。

### 个人授权排队修复
- PASSED 新用户注册和登录。首次授权后与另一工作区同步冲突，CLI_BUSY，未发布个人凭证。授权后读取新增共享 180 秒排队预算，保留单并发。Live API 已重启。

### Live 个人授权复测 · 2026-12-23
- PASSED 个人工作区重新授权后已同步 30 个视频、13 个图片、2 个音频模型。已签发单模型个人 Key 并完成只读联调。

- PASSED 两份个人 Gateway Key 白名单经只读复核，每份允许 2 个模型，拒绝其余 43 个，详见 TEST_REPORT.md。

- PASSED 本机 Live 已开启写入并重启，普通用户已验证纯文本估算及取消确认。

### Models 页交互式 Schema
- PASSED 每张模型卡的 View schema 新增 Parameters、Request Example 和 Raw Schema。参数按生成模式展示中文说明、必填状态、默认值与可选值。根据输入生成校验 cURL、JSON 或生成 cURL。页面不自动发送请求。
- PASSED 兼容旧 Mock 视频参数，区分 Seedance 兼容选项与动态分支。示例使用当前 Schema 版本，不保存密钥。

## 0.4 · 写入与权限 · 2026-12-23

- PASSED Mock、Live 数据库备份与 004 迁移，API 与 Worker 已升级。实际 Live 页面已核对，初始开启、版本 1，未切换。两条历史任务保留。
- PASSED 开关审计、账号授权、用户模型范围、Key 范围和有效期、渠道控制、日月预留、执行并发与审批隔离。见 [操作说明](WRITE_CONTROL.md)。
- PASSED 独立测试 67 项，Chrome 专项 4 项。NOT RUN 真实写入与真实并发压测。

## 0.5 · 可信部署地址与模型同步

- PASSED 迁移 005 已应用于本机 Mock 和 Live，保留开关与历史任务。控制台部署设置、按工作区同步时间、失败重试、模型示例、Swagger、OpenAPI 和签名下载共用可信地址配置。
- PASSED 新 Compose 项目从空卷启动，复用原卷升级。独立 Mock 用户实测 60 秒周期自动刷新。Chrome 跨端口登录与动态示例验证通过。
- NOT RUN 公网发布、外部 DNS 与真实证书、Linux Live 官方授权、真实上传、估价、生成和真实并发。见 [部署指南](DEPLOYMENT.md)。

## Docker 安装向导与使用手册

- PASSED 新增 make install 和 make test-install，向导复用服务端 URL 规则。回环 Mock 私有实例、双域内部 CA 的 Mock SaaS 实例实测安装和复用。增加已有配置及缺卷保护。
- PASSED [用户手册](USER_MANUAL.md)、[部署手册](DEPLOYMENT.md)、[部署提示词](DEPLOYMENT_PROMPT.md) 已接入 README。零提交示例、备份、空库恢复验证见[报告](TEST_REPORT.md)。
- NOT RUN 公网发布、生产 ACME、实际内网开放、已有生产反代切换及任何 Live 调用。

## 新客户首次交付验收

- PASSED 从 GitHub main 的 57cc29c 全新克隆，未复用开发项目配置、账号、浏览器会话和数据卷。独立 Mock 主机名、内部 CA、Chrome 注册及模型权限、任务下载和重启通过。
- PASSED 增加隔离 Chrome 验收脚本，补全 .test 访问、可选依赖和错误码说明。隐私检查支持只有向导实例的全新源码目录。
- NOT RUN 独立 Linux、真实公网、正式证书与 Live。详细边界见[验收报告](TEST_REPORT.md)。

## 发布前隐私检查

- PASSED 管理员登录统一通过数据库密码校验，取消本机密码覆盖。示例、测试和运维脚本同步更新。
- PASSED 公开报告仅保留验证结果与性能信息。隐私检查增加暂存区、CLI 凭证、签名参数和任务标识检查。

## 架构与业务流程文档

- PASSED 首页增加架构总览，补充[模型同步、审批、任务交付和故障恢复](ARCHITECTURE.md)，新增[HTTP 接口索引](ROUTES.md)。
- PASSED 校正调度器检查周期与模型刷新周期的区别，区分 Mac 开发进程和 Compose 部署。

## GitHub 双语文档

- PASSED 保留中文默认首页和中文开发主提示词原文，新增 [English README](../README.en.md)、[英文部署提示词](en/DEPLOYMENT_PROMPT.md) 和 [英文开发主提示词](../Lumina_API_Gateway_Codex_Master_Prompt.en.md)。英文路径覆盖安装、使用、架构、接口和模型矩阵。矩阵生成器保留语言切换入口。

## 控制台与安装向导双语

- PASSED 登录与注册、工作区、个人连接、管理后台、Playground、模型参数与文档、任务和用量支持自动、简体中文、英文。按浏览器语言偏好匹配，手动选择按站点记忆。语言切换不重载页面。
- PASSED 向导按系统区域设置选择语言，支持 LUMINA_LANG 启动指定和 /zh、/en、/auto 中途切换。原有确认词、部署配置和授权策略保留。更新两种语言的首页、部署提示词和使用说明。
