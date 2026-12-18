# Vercel Chat Adapter 接口翻译

## R — 原文
> 适配器只做“接口翻译”，把 Channel SDK 的接口映射到 Vercel Chat SDK 的 Adapter 接口。— 10-vercel-chat-sdk.md

## I — 方法论骨架
适配层复用 Channel SDK 的连接、归一化和流式能力，只处理 threadId 编解码、入站映射、发送、stream 和历史消息格式转换。业务状态和租户隔离留在框架层。

## A1 — 应用示例
原文示例把 chatId/rootId 编成 threadId，post 时反向解码并调用 channel.send，stream 使用原生 CardKit。

## A2 — 触发场景
- “把飞书接到 Vercel Chat SDK。”
- “实现飞书 Adapter 的 post/stream/fetchMessages。”
- 与 `channel-pipeline` 区分：本卡翻译框架接口，不重新实现通道。

## E — 可执行步骤
必需输入：Channel SDK 与 Vercel Chat SDK 的明确版本、双方方法签名、消息类型、threadId 编解码契约和错误模型。缺少版本或接口契约时停止，不生成声称可运行的 Adapter。

1. 建立版本/接口兼容矩阵，标记 initialize、post、stream、fetchMessages 的参数与返回值。
2. 设计可逆 threadId 编码，并提供至少 3 个测试向量（普通 chat、含 rootId、特殊字符）。
3. 实现双向消息映射和流式终态，保留错误、取消和顺序语义。
4. 运行往返 ID、历史消息、流式中断和错误传播测试。
5. 输出 Adapter、测试结果及仍由 runtime 负责的状态/隔离清单。

## B — 边界
不把业务状态塞入不可逆 threadId；不把简化示例当完整错误恢复设计；接口版本不明时只能给设计草案，不能宣称可运行。

## 相关能力
depends-on: `channel-pipeline`。
