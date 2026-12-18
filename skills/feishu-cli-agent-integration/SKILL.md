---
name: feishu-cli-agent-integration
description: |
  当用户要选择、安装、接入、治理或排查飞书 CLI、Channel SDK、MCP 与 Agent 场景时调用；覆盖身份权限、最小工具面、审批审计和特殊交互。纯领星操作或一般飞书使用问题不调用。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: single
  cangjie.bundle-id: bundle.feishu-cli-docs
  cangjie.capability-count: 18
  cangjie.entrypoint-count: 1
---
# 飞书 CLI 开发文档 — 全书能力入口

## 触发与不触发

**适用**：与本书能力域相关的咨询与任务（见下方路由表的意图列）。
**不适用**：
- 不替代飞书开放平台实时 API 文档或当前租户控制台配置。
- 不把旧本地 OpenAPI MCP 当作新项目默认方案。
- 不用于领星 ERP 的具体字段和业务动作。

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 先区分凭据层、交互层和执行层，再选择组件。
2. 身份、权限、资源所有权和发布状态共同决定实际可用性。
3. 运行时发现工具与 Schema，避免把可变结构固化为永久契约。
4. 写操作使用最小工具面、显式确认、审批与写后验证。
5. 故障按版本、连接、身份、权限、资源和产品边界分层定位。

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 选择飞书接入方案；比较 CLI Channel SDK MCP | references/capabilities/layered-selection.md | references/capabilities/identity-authorization.md、references/capabilities/remote-mcp-runtime.md |
| 安装飞书 CLI；验证 CLI 权限；CLI 无法加载 | references/capabilities/cli-bootstrap.md | references/capabilities/identity-authorization.md、references/capabilities/layered-troubleshooting.md |
| 选择 UAT TAT；排查权限不足；判断资源所有权 | references/capabilities/identity-authorization.md | references/capabilities/cli-bootstrap.md、references/capabilities/profile-isolation.md |
| 管理多个飞书应用；并发调用不同账号；防止串应用 | references/capabilities/profile-isolation.md | references/capabilities/identity-authorization.md |
| 一键创建飞书应用；更新已有应用；配置 addons | references/capabilities/device-app-registration.md | references/capabilities/identity-authorization.md、references/capabilities/layered-troubleshooting.md |
| 接入 Channel SDK；设计消息处理；处理流式回复 | references/capabilities/channel-pipeline.md | references/capabilities/vercel-adapter.md、references/capabilities/doc-comment-bot.md |
| 飞书接入 Vercel Chat SDK；实现飞书 Adapter | references/capabilities/vercel-adapter.md | references/capabilities/channel-pipeline.md |
| 内嵌飞书 CLI；设计企业插件；接入凭证审计审批 | references/capabilities/enterprise-extensions.md | references/capabilities/restrict-policy.md、references/capabilities/observer-wrap.md |
| 设计 Restrict 策略；计算命令是否允许；裁剪飞书工具面 | references/capabilities/restrict-policy.md | references/capabilities/policy-diagnosis.md、references/capabilities/observer-wrap.md |
| 排查 command_denied；检查策略来源；CLI 命令被拒 | references/capabilities/policy-diagnosis.md | references/capabilities/restrict-policy.md、references/capabilities/layered-troubleshooting.md |
| 设计命令审计；为写操作加审批；选择 hook | references/capabilities/observer-wrap.md | references/capabilities/enterprise-extensions.md、references/capabilities/restrict-policy.md |
| 调用飞书官方远程 MCP；发现飞书远程 MCP 工具；处理飞书远程 MCP schema 变化 | references/capabilities/remote-mcp-runtime.md | references/capabilities/layered-selection.md、references/capabilities/identity-authorization.md |
| 维护 lark-mcp 旧项目；配置本地 OpenAPI MCP | references/capabilities/legacy-local-mcp.md | references/capabilities/remote-mcp-runtime.md、references/capabilities/identity-authorization.md |
| 安装飞书文档检索 MCP；搜索飞书开发文档 | references/capabilities/doc-search-mcp.md | references/capabilities/layered-selection.md |
| 让 Agent 旁听飞书会议；拉取会中事件 | references/capabilities/meeting-polling.md | references/capabilities/identity-authorization.md、references/capabilities/layered-troubleshooting.md |
| 创建飞书 Slash Command；更新删除指令；排查指令不可见 | references/capabilities/slash-command-lifecycle.md | references/capabilities/identity-authorization.md、references/capabilities/layered-troubleshooting.md |
| 让 Bot 回复飞书文档评论；排查评论事件 | references/capabilities/doc-comment-bot.md | references/capabilities/channel-pipeline.md、references/capabilities/layered-troubleshooting.md |
| 排查飞书 CLI MCP Agent 故障；找不到工具；权限正确仍失败 | references/capabilities/layered-troubleshooting.md | references/capabilities/cli-bootstrap.md、references/capabilities/identity-authorization.md、references/capabilities/policy-diagnosis.md |

**非能力类查询**：
- 书名/作者/章节/整书概览 → references/overview.md
- 术语解释 → references/glossary.md
- 决策规则速查（不需要原文依据时） → references/cheatsheet.md
- 完整意图与关键词索引（本表未覆盖的意图先查这里） → references/capability-index.md

## 加载规则

- 每次任务先读本文件，再按路由表加载 **1** 张能力卡；任务明确跨域时最多加载 2 张。
- 概览/书名类问题不加载能力卡，用「核心原则」与 overview.md 回答。
- 路由表与 capability-index.md 都无法命中的意图，明确告知超出本书范围，不要硬套。

## 边界与判停

- 实时版本、身份、scope、资源授权或目标对象不明确。
- 用户只要求分析而未授权实际写操作。
- 产品处于灰度或文档未给出可靠完成协议。
