# Observer 与 Wrap 选择

## R — 原文
> 只想“看”用 Observer；要“拦 / 改”用 Wrap。— 03 Observer vs Wrap

## I — 方法论骨架
Observer 是不影响主命令的旁观通道，适合审计、埋点和监控；Wrap 包裹真实执行，可在 next 前后审批、限流、改上下文或短路。多个 Wrapper 按注册顺序形成洋葱链。

## A1 — 应用示例
原文经典场景：写类命令先由 Wrap 查询审批，未批准返回 AbortError；Observer 仍记录尝试，但不能承担阻断。

## A2 — 触发场景
- “给写命令加审批。”
- “只想记录审计，不影响执行。”
- 与 `restrict-policy` 区分：Restrict 裁剪静态工具面，Wrap 处理运行时动态条件。

## E — 可执行步骤
1. 判断需求是只观察还是需要拦/改。
2. Observer 定义脱敏事件和失败隔离；Wrap 定义审批、顺序、超时和 AbortError。
3. 用批准、拒绝、异常三类用例验证是否调用 next。
4. 输出审计记录与最终执行状态。

## B — 边界
用 Observer 做审批会形成安全缺口。已被 Restrict 裁掉的命令不会进入真实 Wrap；敏感参数不能无脱敏写入日志。

## 相关能力
composes-with: `enterprise-extensions`, `restrict-policy`。
