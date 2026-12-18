# Slash Command 生命周期

## R — 原文
> 完整流程包括权限、Token、创建、查询、更新删除和清理；POST 创建非幂等，但 command 名称唯一。— 12

## I — 方法论骨架
把 Slash Command 当带服务端 ID、发布版本和客户端缓存的配置资产。创建后持久化 command_id；超时或重名先查询对账；更新和删除按 ID 执行；误删后同名重建会得到新 ID。

## A1 — 应用示例
原文流程从批量注册到客户端可见性验证，再按 PATCH/DELETE 管理；可见性延迟不应立即被当成创建失败。

## A2 — 触发场景
- “创建或批量注册 Slash Command。”
- “指令不可见、重名或需要删除恢复。”
- 与 `doc-comment-bot` 区分：本卡管理命令资产，不处理评论事件。

## E — 可执行步骤
1. 检查机器人、读写权限、应用发布和 TAT。
2. 创建前按名称查询；创建后保存 command_id。
3. 服务端 GET 与客户端面板双重验证，允许缓存延迟。
4. PATCH/DELETE 按 ID；超时先对账，确定未生效才重试。

## B — 边界
不要通过改变名称绕过重复错误。权限后台添加后需新版本发布；网络超时不能证明创建失败。

## 相关能力
composes-with: `identity-authorization`, `layered-troubleshooting`。
