# 输入契约与脚本行为

需要 Python 3.10+ 与 openpyxl；用当前环境的运行时发现工具定位，不将本机Python路径写死进Skill。

## 支持输入

1. 首选规范JSON，数值缺失使用null，不以空字符串/零代替未知。
2. 本次32页完整关键词工作簿（含01产品线报告/05分类关键词资产/06父体关键词关联）。
3. 六页工作簿（含01决策总览/02关键词总库/03父体关键词与布局）。本脚本生成的配套JSON是下一期基线首选，Excel人工删列可能丢失结构。

其他Excel先按字段含义映射为JSON。脚本只接受能识别的结构，遇重复主键、冲突产品线或父子映射不静默合并。

```json
{
  "meta": {
    "schema_version": "1.0", "task_id": "本次任务ID",
    "line_id": "产品线唯一ID", "line_name": "产品线名称", "brand": "品牌",
    "shop_id": "实际店铺ID", "marketplace": "US", "collected_at": "实际采集时间",
    "period": {"start": "2026-10-01", "end": "2026-10-30"},
    "currency": "USD", "timezone": "实际报告时区", "date_basis": "purchase_date",
    "ad_report_type": "实际报告类型", "attribution_window": "实际归因窗口",
    "parent_ad_scope": "advertised_asin或ad_group_filtered等实际口径",
    "mapping_version": "实际推广ASIN映射/归属规则版本"
  },
  "parents": [
    {"parent_asin": "父ASIN", "name": "父体名称", "child_count": 1,
     "sales": 100, "orders": 5, "ad_spend": 20, "gross_profit": 10,
     "source": "源文件/工具与字段", "record_id": "源记录ID"}
  ],
  "products": [
    {"kind": "own", "parent_asin": "父ASIN", "asin": "子ASIN", "sku": "SKU",
     "name": "产品名称", "variant": "实际规格", "title": "标题事实", "bullets": "五点事实"}
  ],
  "keywords": [
    {"keyword": "原始独立搜索词", "category": "核心产品词", "priority": "P0",
     "primary_parent": "父ASIN", "secondary_parents": [], "monthly_searches": 1000,
     "demand_month": "2026-10", "source": "关键词数据来源", "evidence": "原始证据ID或路径",
     "ad": {"impressions": 1000, "clicks": 30, "spend": 20, "orders": 6, "sales": 100,
            "direct_orders": 4, "indirect_orders": 2},
     "market_components": {
       "relevance": {"value": 100, "evidence": "产品事实", "method": "实际属性完全匹配=100"}
     }, "operating_components": {}
    }
  ],
  "associations": [
    {"parent_asin": "父ASIN", "keyword": "原始独立搜索词", "role": "主归属",
     "relevance": "高", "basis": "实际规格与意图证据", "child_asins": ["子ASIN"],
     "seo_positions": ["Title"], "ppc_group": "核心精准", "ppc_advice": "验证建议",
     "observed_coverage": true, "organic_rank_proxy": 12, "rank_date": "实际排名日期",
     "ad": {}, "source": "归属与广告数据来源"}
  ],
  "actions": [],
  "notes": [{"category": "完整性", "item": "采集控制", "content": "接口总数/去重数/花费控制及缺口", "source": "原始响应"}]
}
```

上例数值只解释结构，不是默认值或用户数据。meta缺失口径不能猜填；`--metadata <JSON>`只合并经核验字段。导入旧Excel时部分口径无法恢复，跨期比较自然保持待验证。

## 主键与粒度

- keyword_id：产品线ID+最小规范化搜索词的稳定摘要；仅合并大小写/首尾空白/重复空白。原词保存在source_fields；不合并单复数、拼写或同义词的需求和表现。
- association_id：产品线ID+父ASIN+规范关键词。不同统计周期应分别运行，不能混在一行中。
- products：自有子体以父ASIN+子ASIN+SKU区分，子体数量按唯一ASIN，不按SKU行数。竞品可对标多个父体。
- 来源记录保留source_fields和record_id；运行文件另带task_id及源文件SHA256。raw归档路径放notes，脚本不覆盖原始文件。
- monthly_searches是第三方需求；keyword.ad是独立全线查询或严格去重数据，不能从associations相加生成。association.ad的真实粒度由meta.parent_ad_scope声明。

分项须包含value/evidence/method，缺一则不参与评分。经营organic还需`source_type: "own_operating"`证明使用自有实际经营，而非第三方排名。旧表只有数值没有分项证据时保存在source_fields，重新评分标待验证，不能自动视为完整。第三方自然排名从不映射到经营organic。

## 建议与人工行动

actions可包含action_id、priority、parent_asin、module、keyword、action、evidence、condition、owner、status、result、child_asins。至少有action/evidence/condition才进入已成形任务；缺失时保留并标待补充。脚本建议和人工提供建议分开标来源。

默认候选筛选：>=10点击、>=3广告订单、订单不大于点击、ACOS<30%、高相关、有明确兼容子体。属于效率候选，不是利润词。若父体广告粒度不是advertised_asin/sku/explicit_attributed，则候选建议先核验归属。异常订单>点击保留原值并标注，不进入自动增长候选。

## 输出

每次创建带运行时间的六页Excel、canonical snapshot JSON、建议Markdown和validation JSON。源文件不修改；历史未观察词保留，当前指标留空。当前与上期行动记录并入行动清单，保留action_id、负责人、状态、结果，新增脚本任务另有来源。

快照用于后续运行，建议页是待审核初稿。运行前后的父体/子体/关键词/关联数量、关键值、兼容子体和评分完整性需核验。文件生成时间与数据采集时间分开显示。
