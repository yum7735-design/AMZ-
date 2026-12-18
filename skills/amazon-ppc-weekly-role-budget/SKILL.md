---
name: amazon-ppc-weekly-role-budget
description: Analyze an Amazon product-target workbook each week with Lingxing 30/14/7-day operating and advertising data, classify child-ASIN roles within each parent, and produce child-specific TACOS and daily-budget recommendations. Use for recurring parent/child PPC reviews, traffic-driver allocation, or bulk weekly budget planning; not for executing ad changes without a separately authorized change list.
---

# Amazon PPC Weekly Role Budget

Build a repeatable weekly PPC operating report in which profit is a constraint, not the only allocation rule. Distinguish traffic-driver children from main-volume, profit, naturally converting, clearance, inefficient, and long-tail children by comparing them with siblings under the same parent.

## Required dependencies

1. Read and follow `amazon-ppc-parent-optimizer` for attribution, parent/child diagnosis, execution safety, and monitoring.
2. Read and follow `lingxing-mcp-operations` for every Lingxing call. Use the live `help -> search -> action` sequence; do not reuse remembered schemas.
3. Read [references/methodology.md](references/methodology.md) for the role, TACOS, budget, and report rules.

## Inputs

Accept a product-target workbook and optional business constraints. Prefer these source columns when present:

- `店铺`, `SKU`, `父体品名`, `父ASIN`, `ASIN`, `品名`;
- `产品线`, `定位`, `状态`, `售价`, `利润`;
- inventory, ranking, owner, and target fields when supplied.

The source workbook is authoritative for internal parent and child product names. Do not replace `父体品名` or `品名` with Amazon Listing titles. Use Listing titles only as a clearly identified fallback.

Some exported workbooks contain valid rows but an incorrect worksheet dimension such as `A1`. If ordinary spreadsheet readers return only one row, run:

```powershell
python scripts/extract_product_targets.py --input "<source.xlsx>" --output "<normalized.json>"
```

The script reads OOXML worksheet rows directly and preserves ASIN/SKU strings.

## Weekly workflow

1. Use the last complete US marketplace day as the common end date. Construct inclusive 30-, 14-, and 7-day windows.
2. Resolve every store SID and advertising Profile ID from live Lingxing data.
3. Read operating sales, orders, advertising spend, profit, and replenishment/inventory evidence for all source child ASINs.
4. Read spend-positive advertised-product rows and aggregate them by advertised child ASIN for each window. Treat absent rows as `无广告样本`, not CVR zero.
5. Read campaign, keyword, target, and search-term detail only for material winners, deteriorating entities, inefficient children, or requested products. Do not claim child-specific search-term causality unless the returned grain proves it.
6. Classify roles relative to siblings under the same parent, calculate economic ceilings, role-adjusted TACOS, target CPC, and recommended daily budget.
7. Compare the result with the latest prior weekly report when available. Highlight role, target-TACOS, budget, conversion, and risk changes.
8. Generate a date-stamped Excel report under `D:\CodexProjects\amazon-ppc-weekly-analysis\<YYYY-MM-DD>` unless the user specifies another location.

## Required report sheets

- `子体角色与预算`: internal names, 30/14/7 operating and advertising metrics, role, confidence, target TACOS/ACOS/CPC, and budget.
- `父体角色分配`: parent totals, role counts, traffic-driver ASINs, budget allocation by role, and diagnosis.
- `引流款清单`: evidence, profit ceiling, current/recommended budget, and expansion guardrails.
- `低效款清单`: clicks, orders, CVR, TACOS/ACOS, spend, and next diagnostic action.
- `周度变化`: prior-week versus current-week role, TACOS, budget, CVR, sales pace, and risk changes when a prior report exists.
- `口径与方法`: exact dates, timezone, data availability, attribution differences, fallbacks, row limits, and execution status.

## Execution boundary

Weekly or automated runs are analysis-only by default. They may generate reports and recommendations but must not modify campaigns, budgets, bids, placements, targets, or negatives.

If the user asks to execute changes:

1. create an exact-ID change list;
2. enforce the user's budget and change ceilings;
3. obtain explicit authorization for that displayed list;
4. follow the parent optimizer's execution and readback rules.

Do not treat authorization from an earlier week as standing authorization for a later weekly run.

## Completion checks

Before delivering the report, verify:

- every source child appears exactly once;
- parent/child names come from the source workbook when available;
- no target TACOS exceeds the child's economic ceiling;
- no stopped child receives a positive recommended budget;
- operating TACOS and advertising-product ACOS/CVR remain separately labeled;
- zero-spend or missing advertising rows are not interpreted as zero conversion;
- child budgets reconcile to parent and report totals;
- no advertising write occurred during an analysis-only run.
