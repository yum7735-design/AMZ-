# 企业扩展点职责路由

## R — 原文
> 六个扩展点分为基础能力与命令行为：Credential、Transport、Restrict、Observer、Wrap、On。— 03-embed-cli-in-agent.md

## I — 方法论骨架
按变化发生的层选择扩展点：Credential 取凭证，Transport 管 HTTP，Restrict 在启动期裁工具，Observer 旁观审计，Wrap 在运行时拦截或改写，On 管进程启动与退出。使用最窄点能降低耦合和越权。

## A1 — 应用示例
原文完整示例把凭证从企业系统读取、用 Transport 注入追踪、Restrict 裁剪命令、Observer 记审计、Wrap 审批写操作。

## A2 — 触发场景
- “把飞书 CLI 内嵌到企业 Agent。”
- “凭证、网关、审计、审批分别放在哪？”
- 与 `observer-wrap` 区分：本卡做总体职责路由，后者细化审计和拦截。

## E — 可执行步骤
1. 把需求分类为凭证、网络、启动裁剪、旁观、运行拦截、生命周期。
2. 为每类选择一个主扩展点，写清输入、失败策略和数据敏感性。
3. 检查插件冲突、顺序和 fail-closed/fail-open 语义。
4. 输出扩展架构和端到端验证计划。

## B — 边界
Credential 接管 Account 后也接管 Token；Transport 不应覆盖认证头；多个 Restrict 贡献者会冲突；生命周期 hook 不适合逐命令审批。

## 相关能力
composes-with: `restrict-policy`, `observer-wrap`。
