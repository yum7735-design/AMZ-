# 规范输入结构

核心脚本接收 UTF-8 JSON，顶层包含 `config`、`records`，可选 `sources`。

## config

| 字段 | 类型 | 含义 |
|---|---:|---|
| `start_date` | `YYYY-MM-DD` | 促销开始日 |
| `check_date` | `YYYY-MM-DD` | 中期检查日 |
| `end_date` | `YYYY-MM-DD` | 清理截止日 |
| `bulk_recovery_rates` | 数组 | 批量清货毛回收率，如 `[0.05, 0.10]` |
| `primary_bulk_recovery_rate` | 数字 | 主决策回收率，通常为 `0.05` |
| `promo_discounts` | 数组 | 促销折扣率，如 `[0.40, 0.50]` |
| `primary_promo_discount` | 数字 | 推荐预案使用的折扣率 |
| `average_inventory_factor` | 数字 | 完整周期平均库存系数，缺省 `0.5` |
| `commission_rate_default` | 数字 | 缺少 SKU 佣金率时的默认值 |
| `ad_daily_budget_by_product_line` | 对象 | 产品线每日总广告费，如 `{"螺丝套件": 15}` |
| `currency` | 字符串 | 缺省 `USD` |

日期均按含首尾日计算。检查日前阶段天数也按含首尾日计算。

## records

每条记录代表一个 SKU。字符串字段：

- `priority`：P0/P1/P2；也可留空，由 `sell_out_stop` 和 `long_term_sellable_months` 推导。
- `category`、`sku`、`name`、`asin`、`product_line`、`parent_asin`、`parent_name`、`store`。
- `sell_out_stop`：布尔值；表示卖完不再销售。

数量和销量字段：

- `fba_available`
- `long_term_inventory`
- `suggested_qty`：可留空，由优先级推导。
- `sell_through`：普通数字，不是百分比。
- `long_term_sellable_months`
- `current_7d_sales`

单件费用字段：

- `price`
- `product_cost_unit`
- `first_mile_unit`
- `fba_fee_unit`
- `liquidation_processing_fee_unit`
- `disposal_fee_unit`
- `monthly_storage_fee_unit`
- `long_term_storage_fee_unit`
- `commission_rate`：留空时使用 config 默认值。

允许另外提供同名 `*_total` 字段；若单件值缺失且总额存在，脚本按建议处理数量折算。费用均使用正数输入，脚本负责把成本从净损益中扣除。

## sources

可记录数据来源和说明，例如：

```json
{
  "workbook": "库存计划.xlsx",
  "policy_sheet": "清货政策",
  "storage_source": "飞书多维表格链接",
  "notes": ["5%为主口径", "广告预算为产品线总预算"]
}
```

## 映射规则

- SKU 是主键；若同一 SKU 多行，先确认是否为不同店铺或仓库，再决定是否聚合。
- 父 ASIN 缺失时写 `未匹配父ASIN`，不得用子 ASIN 冒充。
- 长期库存应截断到 `[0, FBA可售库存]`。
- 币种不同必须先统一，不能直接相加。
- 政策按尺寸/重量分段时，先匹配分段，再填单件处理费或弃置费。
