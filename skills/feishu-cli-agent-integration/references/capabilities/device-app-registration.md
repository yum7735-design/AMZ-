# Device Authorization 应用创建与更新

## R — 原文
> SDK 返回验证链接；用户扫码确认后自动注册应用并返回 App ID、App Secret，也可传 appId 更新已有应用。— 04-05

## I — 方法论骨架
设备授权把注册拆成生成短时链接、用户确认、客户端轮询和返回凭据。创建、更新和最小权限由 createOnly、appId、addons.preset 分流；addons 默认只增量叠加，形状合法不代表平台目录中名称有效。

## A1 — 应用示例
原文跨语言示例：监听二维码就绪与状态回调，用户确认后取得凭据；拒绝、取消、过期或 slow_down 必须进入明确终态。

## A2 — 触发场景
- “用 SDK 一键创建飞书应用。”
- “如何更新已有应用但避免误覆盖？”
- 与 `cli-bootstrap` 区分：本卡注册/更新应用，后者安装执行工具。

## E — 可执行步骤
1. 明确新建或更新、SDK 版本、preset 与 addons。
2. 调用 registerApp，展示短时单用户链接。
3. 按 polling/slow_down/domain_switched 等状态轮询，设置超时。
4. 成功后安全保存凭据并核对确认页配置；失败则按终态结束。

## B — 边界
不长期保存或多人转发链接；不把 addons 当完整覆盖。敏感配置走专用 OpenAPI，凭据生产存储与轮换需外部系统。

## 相关能力
composes-with: `identity-authorization`, `layered-troubleshooting`。
