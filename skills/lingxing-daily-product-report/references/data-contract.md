# Daily data contract

Read this reference when executing a report.

## Scope and identity

Read every non-empty product row from the configured workbook. Use exact SKU and ASIN membership for strict product filtering. Preserve all Lingxing string IDs character-for-character.

Resolve current advertising profiles and Lingxing shop IDs before report reads. Join identifiers only when they come from the same returned shop row.

## Lingxing datasets

Discover and retrieve the live schema for every tool before calling it.

| Dataset | Preferred Lingxing tool | Scope rule |
|---|---|---|
| Advertising shops | `ad_auth_shops` | Resolve profile IDs and shop identity |
| Shop/country options | `customer_review_country_sellers` | Resolve Lingxing SIDs and country IDs |
| Strict ad product | `ad_campaign_product_report` | Query each profile for the date, paginate, then retain exact workbook SKU or ASIN |
| Campaign | `ad_campaign_report` | Filter by scope SKU list and date impressions greater than zero |
| Ad group | `ad_campaign_group_report` | Filter by scope SKU list, sort by impressions descending, retain impressions greater than zero |
| Portfolio | `ad_portfolio_report_shop` | Retain portfolio IDs used by scoped campaigns |
| Keyword | `ad_campaign_keyword_report` | Filter by scoped ad-group IDs and impressions greater than zero |
| Targeting | `ad_campaign_targeting_report` | Filter by scoped ad-group IDs and impressions greater than zero |
| Search term | `ad_campaign_search_term_report` | The live schema may accept only one ad-group ID; query scoped groups separately or filter a complete same-date extract by exact ad-group ID |
| Product-scope performance | `business_dashboard_performance_details` and totals | Use `dimension=seller`, `searchField=msku`, and scope SKUs to obtain traffic and conversion by shop |
| MSKU profit | `query_order_profit_list` | Use `search_field=seller_sku`, scope SKUs, `summary_field=msku`, and paginate by documented offset |
| Return-date returns | `analytics_order_analysis_lists` | Use `dateType=0`, `searchField=msku`, and scope SKUs |
| Order cohort returns | `analytics_order_analysis_lists` | Same filters with `dateType=1` |

Use a report date range whose start and end are both the target date. Use the largest permitted page size. Keep filters stable across pages and advance only the documented pagination field.

## Attribution rules

`ad_campaign_product_report` is the strict product advertising source. It must have zero rows outside the scope workbook.

Campaign, group, keyword, targeting, and search-term tables describe advertising structures associated with the scoped products. A shared campaign or ad group may also contain other products, so do not use those structural tables as strict SKU attribution. State this in the workbook notes.

## Staging page format

Each JSONL file contains one object:

```json
{
  "type": "page",
  "run_id": "...",
  "dataset": "ad_product",
  "page_no": 1,
  "period_start": "YYYY-MM-DD",
  "period_end": "YYYY-MM-DD",
  "request_params": {},
  "response_meta": {"traceId": "..."},
  "records": []
}
```

The staging directory also contains one `type=run` record with date, timezone, source, and notes.

## Expected database views

- `v_product_scope`
- `v_ad_product_weekly`
- `v_profit_msku_weekly`
- `v_return_msku_weekly` (return-date default)
- `v_return_msku_order_cohort`
- `v_product_weekly_core`

The historical view names retain `weekly` for compatibility even when the period is one day.

