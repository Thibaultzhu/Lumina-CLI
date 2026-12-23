# 1.0.3 官方合同调查

## 0.2 动态目录

本节和[逐模型矩阵](MODEL_COVERAGE.md)替代下方初始阶段的单模型限制。官方 CLI 1.0.3 只读查询三类 list、逐条 detail 和 skill。视频取 list 中 ID、type、task_type 对应的 detail 版本，避免把同系列的其他版本并入。图片详情使用 id 和 inference_types，音频使用 inference_type。Seed Speech 动态 Skill 自动分页读取声音，35 个 ID 均匹配语言表。没有真实上传、估算和生成。

## 0.1 历史调查

2026-12-23 从 https://lumina-cli.tos-ap-southeast-1.bytepluses.com/lumina/ 获取 VERSION、skill.zip 和 1.0.3/SHA256SUMS。包 SHA256 224e27639673f8f319278d43f89cfdb9b1d8c8681c895c09e71696ccd9e01942。读 SKILL.md、scripts/install.md、commands/{auth,me,user,model,resource,credits}.md、concepts/output-and-errors.md、references/media-generation.md。
 
能力 | 依据 | 实测
---|---|---
登录及失效 | auth login-web，me 本机，user current 远端，MCP_AUTH_* | 待验证
模型发现与 Schema | model list/detail/skill --video，普通 variants，2.5 modes | UNTESTED
提交与查询 | model run --type … --inputs … --no-wait，data.id，model task，根 video | UNTESTED
暂存 | resource upload，根 store_ids，使用 store_id | UNTESTED
估算 | model estimate --video --type …，credits summary，十进制 current_available | UNTESTED
格式 | --output json，stdout 单行，stderr 错误，根 log_id | 待验证
超时、取消、幂等、并发 | 只轮询已知 ID，未验证主动取消或幂等 | UNKNOWN
远程 | Linux arm64/x64 安装协议，copy-key | UNTESTED

本机 PASSED：安装脚本指定隔离 HOME、--install-dir、--skill-dir 和 --skip-path。install --output json 返回受管目录，逐字节复核上述 10 份资料相同。version --output json 报 CLI/Skill/latest 均为 1.0.3，managed=true。根 help、auth login-web、me、user current、model list/detail/skill/run/task/estimate、resource upload、credits summary 的 --help 已执行。me --output json 在 stderr 返回 MCP_AUTH_MISSING，auth list 为 0 项，未发起生成。真实登录 BLOCKED。

后续 PASSED（替代初始无凭证结论）：用户在 Mac 上批准 auth login-web。回调 saved=true，凭证 id 与 auth list 活动项一致，活动身份、me.user、user current.data 一致，远端 code=0。回调 user_name 为凭证别名，不能直接与远端昵称比较。stderr 同时出现 Node 弃用警告，stdout 独立解析。

model list --video 返回 30 项。对 Seedance 1.0 Fast 的 8823249172120730323 和 8823249172120730324 执行 detail + skill 并完整读取动态 Markdown，两个 detail 均有 i2v 与 t2i2v，使用 list 的对应分支，版本 8412679172128963121 和 8412679172128963122。img 为单字符串 Store ID。prompt ≤500，frames 49–289，本项目只开放 49/121，480p、720p、1080p，1:1、3:4、4:3、9:16、16:9、21:9。固定 seed=-1、camerafixed=false。只读适配器及真实数据库同步通过，未推断其他模型或状态。

**当前启用的真实映射**。1.0 Fast 的 49/121 帧估算均返回 MCP_FEATURE_UNAVAILABLE，已停用。Seedance 2.0 Mini 6038371311067276384，x2v 版本 8639568348849465268。已读完整动态 skill，包括 x2v、flf、ev 三分支，使用 list 中 x2v，文字必填，图像为可选 mm 数组内 type=img、id_type=store_id、id 来自 store_ids[0]，不使用 flf。detail 允许 97–361 帧；发布 97、121，480p/720p，比例由同步读取，seed=-1、with_audio=true。上游提示词 5000，网关收窄到 1200。以该记录替代前述 1.0 映射。
- PASSED：model estimate、credits summary、resource upload、model run --no-wait、model task、根 video 及保留原查询下载、根 log_id。真实任务观察到 running。拒绝其他工作流。终态以 video 或失败证据判断，未知状态有限轮询后交人工。

## 最终证据

| 能力 | 结果 |
|---|---|
| macOS 受管安装、隔离 HOME、登录与非交互身份校验 | PASSED |
| 受权目录、动态 Skill + detail、白名单发布 | PASSED，当前只开放 seedance-mini |
| 单图暂存、Store ID、估算、额度、T2V / I2V 提交与查询 | PASSED，各提交一次 |
| 原始 URL 下载与本地签名转存 | PASSED，实测主机 lumi-api.console.byteplus.com |
| 认证缺失、估算功能不可用 | PASSED，观察 MCP_AUTH_MISSING 和 MCP_FEATURE_UNAVAILABLE |
| 过期、限流、超时、异常退出与损坏输出 | fixture PASSED，真实 NOT RUN |
| 取消和上游幂等 | UNKNOWN，未开放 |
| 真实并发、远程 Linux CLI 认证 | NOT RUN |

详细时延、重试与文件校验见 [测试报告](TEST_REPORT.md)。
