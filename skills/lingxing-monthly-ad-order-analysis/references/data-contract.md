# 数据合同

## 产品清单

支持 `.xlsx`。脚本会在工作簿中寻找同时包含以下字段的工作表，接受括号内别名：

- `SKU`
- `子ASIN`（`ASIN`）
- `父ASIN`
- `父体品名`
- `店铺`（`店铺名称`）

唯一键为 `店铺 + 子ASIN`。重复键必须在运行前修正。

## 月度指标 JSON

顶层是数组，每个对象对应一个清单子体。必填字段：

```json
{
  "shop": "haisstronica-US",
  "asin": "B0EXAMPLE",
  "orders": 100,
  "direct_orders": 60,
  "indirect_orders": 40,
  "spend_usd": 125.5,
  "clicks": 200
}
```

可选字段：

```json
{
  "sales_usd": 900.0,
  "ad_sales_usd": 350.0,
  "direct_sales_usd": 250.0,
  "indirect_sales_usd": 100.0,
  "ad_units": 110,
  "direct_units": 65,
  "indirect_units": 45
}
```

其中 `sales_usd` 必须是产品同月总销售额，不是广告销售额。没有可靠总销售额时省略。

## Other ASIN 工作簿

必需字段：`店铺名称`、`投广告的ASIN`、`广告父ASIN`、`成交的ASIN`、`成交父ASIN`、`销量`、`订单`。

销售额接受 `广告销售额-本币`、`销售金额($)` 或 `销售额(含vCPM)`。对于美国店铺按 USD 输出。

## 规范化领星字段

- `spends` → `spend_usd`
- `orders` → `orders`
- `direct_orders` → `direct_orders`
- `indirect_orders` → `indirect_orders`
- `clicks` → `clicks`
- `sales` → `ad_sales_usd`
- `direct_sales` → `direct_sales_usd`
- `indirect_sales` → `indirect_sales_usd`
- `ad_units` / `direct_units` / `indirect_units` 保持同名

查询返回的第一条汇总行可能没有 ASIN/SKU，但包含该搜索条件下的汇总指标；逐 ASIN 查询时使用该汇总行，随后校验返回明细确实包含请求 ASIN。
