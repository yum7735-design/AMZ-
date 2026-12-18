# Restrict 规则求值与最小工具面

## R — 原文
> 单条 Rule 的 Allow/Deny/MaxRisk/Identities 是 AND；多条 Rule 之间是 OR。— 03 Restrict

## I — 方法论骨架
每条规则内部所有维度都要满足才放行；多条规则任一放行即可。Deny 只作用于所在规则，不会跨规则全局覆盖。未标风险命令默认拒绝，全局禁止必须在每条可能放行的规则中体现。

## A1 — 应用示例
合成演练：规则 A 允许 doc 读写但拒绝 delete，规则 B 允许高风险管理员身份；普通用户 delete 被 A 拒绝，但若 B 也匹配仍可能放行，因此需同时修 B。

## A2 — 触发场景
- “这组 Restrict 规则为什么仍放行？”
- “怎样按身份和风险裁剪命令？”
- 与 `observer-wrap` 区分：本卡启动期决定工具面，Wrap 运行时审批。

## E — 可执行步骤
1. 列出每条规则的 Allow、Deny、MaxRisk、Identities 和未标风险策略。
2. 对目标命令逐规则计算所有维度 AND。
3. 汇总多规则 OR，标出任何意外放行路径。
4. 输出最小修订和正/负测试；未知风险默认拒绝。

## B — 边界
不要凭直觉把 Deny 当全局否决。策略修改不能替代运行时金额、对象等动态审批。

## 相关能力
composes-with: `policy-diagnosis`, `observer-wrap`。
