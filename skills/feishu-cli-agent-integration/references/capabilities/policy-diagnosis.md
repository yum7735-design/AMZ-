# 命令拒绝只读诊断

## R — 原文
> 排查时先用两个只读命令：`config policy show` 看裁剪规则，`config plugins show` 看插件与 hook。— 03

## I — 方法论骨架
command_denied 首先是策略事实问题。先确认生效策略和贡献插件，再读取 layer、reason_code、rule_name，区分路径、风险、身份、未注解、strict-mode 或多规则未命中，最后只改最小条件。

## A1 — 应用示例
原文诊断流程：命令被拒时不先调用业务 API，而是用两个只读命令查出插件提供的 Restrict 规则和 denied_paths。

## A2 — 触发场景
- “为什么命令返回 command_denied？”
- “policy.yml 改了但没有生效。”
- 与 `layered-troubleshooting` 区分：本卡只处理策略拒绝。

## E — 可执行步骤
1. 收集命令路径、完整错误 envelope 和版本。
2. 运行 policy show 与 plugins show，确认来源。
3. 按 reason_code 定位具体维度和规则。
4. 提出最小修复并用一条允许、一条拒绝用例复验。

## B — 边界
外部审批系统拒绝需查其日志；网络、token 和 scope 错误不属于 Restrict 诊断。

## 相关能力
depends-on: `restrict-policy`; fallback: `layered-troubleshooting`。
