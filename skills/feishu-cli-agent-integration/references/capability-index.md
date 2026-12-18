# 能力索引（完整版）

| capability_id | 标题 | 重要度 | 意图 | 关键词 | 能力卡 |
|---|---|---|---|---|---|
| cap.feishu-cli-docs.layered-selection | 三层能力选型 | critical | 选择飞书接入方案；比较 CLI Channel SDK MCP | 凭据层、交互层、执行层、architecture、selection | capabilities/layered-selection.md |
| cap.feishu-cli-docs.cli-bootstrap | CLI 安装授权验证闭环 | high | 安装飞书 CLI；验证 CLI 权限；CLI 无法加载 | install、auth login、restart、verify、CLI | capabilities/cli-bootstrap.md |
| cap.feishu-cli-docs.identity-authorization | 身份所有权与权限选择 | critical | 选择 UAT TAT；排查权限不足；判断资源所有权 | UAT、TAT、token、scope、ownership、permission | capabilities/identity-authorization.md |
| cap.feishu-cli-docs.profile-isolation | 多 Profile 并发隔离 | high | 管理多个飞书应用；并发调用不同账号；防止串应用 | profile、multi-app、concurrency、isolation | capabilities/profile-isolation.md |
| cap.feishu-cli-docs.device-app-registration | Device Authorization 应用创建与更新 | high | 一键创建飞书应用；更新已有应用；配置 addons | Device Authorization、registerApp、addons、createOnly、appId | capabilities/device-app-registration.md |
| cap.feishu-cli-docs.channel-pipeline | Channel SDK 消息处理管线 | high | 接入 Channel SDK；设计消息处理；处理流式回复 | Channel SDK、NormalizedMessage、websocket、rendering | capabilities/channel-pipeline.md |
| cap.feishu-cli-docs.vercel-adapter | Vercel Chat Adapter 接口翻译 | medium | 飞书接入 Vercel Chat SDK；实现飞书 Adapter | Vercel Chat SDK、adapter、threadId、stream | capabilities/vercel-adapter.md |
| cap.feishu-cli-docs.enterprise-extensions | 企业扩展点职责路由 | critical | 内嵌飞书 CLI；设计企业插件；接入凭证审计审批 | Credential、Transport、Restrict、Observer、Wrap、On | capabilities/enterprise-extensions.md |
| cap.feishu-cli-docs.restrict-policy | Restrict 规则求值与最小工具面 | critical | 设计 Restrict 策略；计算命令是否允许；裁剪飞书工具面 | Restrict、allow、deny、risk、fail-closed | capabilities/restrict-policy.md |
| cap.feishu-cli-docs.policy-diagnosis | 命令拒绝只读诊断 | high | 排查 command_denied；检查策略来源；CLI 命令被拒 | command_denied、policy show、plugins show、reason_code | capabilities/policy-diagnosis.md |
| cap.feishu-cli-docs.observer-wrap | Observer 与 Wrap 选择 | critical | 设计命令审计；为写操作加审批；选择 hook | Observer、Wrap、middleware、approval、audit | capabilities/observer-wrap.md |
| cap.feishu-cli-docs.remote-mcp-runtime | MCP 运行时发现与调用 | critical | 调用飞书官方远程 MCP；发现飞书远程 MCP 工具；处理飞书远程 MCP schema 变化 | 飞书远程 MCP、Lark remote MCP、initialize、tools/list、tools/call | capabilities/remote-mcp-runtime.md |
| cap.feishu-cli-docs.legacy-local-mcp | 旧本地 OpenAPI MCP 最小配置 | medium | 维护 lark-mcp 旧项目；配置本地 OpenAPI MCP | lark-mcp、local MCP、token-mode、preset.light、-t | capabilities/legacy-local-mcp.md |
| cap.feishu-cli-docs.doc-search-mcp | 开发文档检索 MCP | medium | 安装飞书文档检索 MCP；搜索飞书开发文档 | recall-developer-documents、open doc search、official docs | capabilities/doc-search-mcp.md |
| cap.feishu-cli-docs.meeting-polling | 会议发现与增量轮询 | medium | 让 Agent 旁听飞书会议；拉取会中事件 | meeting_id、page_token、polling、meeting | capabilities/meeting-polling.md |
| cap.feishu-cli-docs.slash-command-lifecycle | Slash Command 生命周期 | high | 创建飞书 Slash Command；更新删除指令；排查指令不可见 | slash command、command_id、idempotency、cache | capabilities/slash-command-lifecycle.md |
| cap.feishu-cli-docs.doc-comment-bot | 云文档评论 Bot 接入 | high | 让 Bot 回复飞书文档评论；排查评论事件 | comment_add、websocket、document authorization、bot | capabilities/doc-comment-bot.md |
| cap.feishu-cli-docs.layered-troubleshooting | 分层故障排查阶梯 | critical | 排查飞书 CLI MCP Agent 故障；找不到工具；权限正确仍失败 | troubleshooting、version、connection、auth、permission、resource | capabilities/layered-troubleshooting.md |
