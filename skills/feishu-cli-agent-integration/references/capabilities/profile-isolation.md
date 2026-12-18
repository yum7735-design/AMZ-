# 多 Profile 并发隔离

## R — 原文
> 调用命令时传入 `--profile`，只在当前调用使用该应用；多进程并发安全。— 02-cli-introduction.md

## I — 方法论骨架
每个应用维护独立 Profile。交互式单任务可改变默认项；自动化或并发任务必须在每条命令上显式绑定 Profile，避免共享磁盘默认状态导致串应用、串用户或错误写入。

## A1 — 应用示例
原文示例：两个任务并发运行时分别传入 Profile A/B，即使默认 Profile 被另一进程切换，调用仍落到预期应用。

## A2 — 触发场景
- “同一台机器怎么管理多个飞书应用？”
- “并发 Agent 如何避免串账号？”
- 与 `identity-authorization` 区分：Profile 选择配置集合，身份能力判断调用主体。

## E — 可执行步骤
1. 建立命名清晰的 Profile 并列出 App、用户、tokenStatus。
2. 为任务建立明确的 Profile 映射。
3. 并发命令逐条传入 Profile；执行前后记录实际选中项。
4. 缺少或冲突时停止，不自动回退默认值。

## B — 边界
Profile 不是集中密钥系统，也不解决跨主机同步和轮换。单次查询可使用默认项，但生产自动化应显式绑定。

## 相关能力
composes-with: `identity-authorization`。
