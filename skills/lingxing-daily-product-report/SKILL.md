---
name: lingxing-daily-product-report
description: Generate a validated previous-day Lingxing product advertising and operations report as SQLite and Excel, scoped to SKUs/ASINs from a product workbook. Use for daily Lingxing product reports and scheduled report runs; do not use for unrelated Lingxing queries or advertising mutations.
---

# Lingxing Daily Product Report

Generate one calendar day's product-scoped advertising and operations data, then deliver a validated SQLite database and readable Excel workbook.

## Defaults

- Timezone: `Asia/Shanghai`.
- Target date: the previous calendar day unless the user explicitly supplies a date.
- Product scope workbook: `C:\\Users\\123456\\Desktop\\广告报告\\产品目标11_子体信息_余明珠.xlsx`.
- Output root: `D:\\CodexProjects\\lingxing-ad-db\\daily\\YYYY-MM-DD`.
- Output names:
  - `lingxing_product_daily_YYYY-MM-DD.sqlite`
  - `领星产品广告经营日报_YYYY-MM-DD.xlsx`

Honor explicit alternative paths or dates. Never modify the source workbook.

## Workflow

1. Resolve the target date in `Asia/Shanghai` and create a date-specific staging directory on D drive.
2. Read the workbook's product sheet. Preserve SKU, ASIN, parent ASIN, shop, status, and all source columns. Treat identifiers as strings and deduplicate by exact SKU.
3. Use the existing `lingxing-mcp-operations` skill for every Lingxing read. Retrieve live schemas using `help -> search -> action`; never reuse cached parameters.
4. Pull only product-scoped data. Read [references/data-contract.md](references/data-contract.md) for endpoint relationships, pagination, strict product attribution, and operating metrics.
5. Save each response page as JSONL containing the run metadata, request parameters, response metadata, and records. Keep tool trace IDs.
6. Use the bundled scripts in order:
   - `scripts/lingxing_sqlite_importer.py`
   - `scripts/create_lingxing_views.py`
   - `scripts/export_lingxing_excel.py`
   - `scripts/validate_daily_report.py`
7. Build to temporary filenames. Replace the date's final files only after validation succeeds. A rerun for the same date must be idempotent and must not delete unrelated dates or files.
8. Report the generated paths and a compact summary: scope SKUs, strict product ad spend/sales/orders, operating sales/units/gross profit, returns, and any unavailable dataset.

Use the bundled workspace Python returned by `load_workspace_dependencies`; do not assume a system Python or external packages.

## Required output

The SQLite database must retain raw page payloads and field mappings; product scope; strict product-level advertising; related advertising structures; product-scoped shop performance; MSKU profit and costs; returns by return date and order-date cohort; and readable views including `v_product_weekly_core`, even for a single-day report.

The Excel workbook must include readable sheets for usage notes, product summary, shop performance, ad products, profit, returns, campaigns, ad groups, keywords, targeting, search terms, and product scope.

## Validation and stop conditions

- Require zero out-of-scope rows in strict ad-product, profit, and return views.
- Require one product-summary row per unique scope SKU.
- Reopen the generated workbook and compare its key totals with SQLite.
- Treat a Lingxing envelope success with a business-level failure as a failure.
- Retry a read page once only when the failure is clearly transient. Keep successful pages and retry only the failed page.
- If a required live schema, shop identity, workbook, or permission is unavailable, do not guess or publish partial files as final. Preserve staging data and report the exact failed tool, stage, message, and trace ID.

## Scheduled runs

This skill is designed for unattended daily runs. Scheduled tasks need the computer powered on, the desktop app running, and filesystem permissions that allow reading the source workbook and writing the D-drive output directory.

The scheduled prompt should explicitly invoke `$lingxing-daily-product-report`, request the previous day's report, and instruct the run to publish files only after validation.

