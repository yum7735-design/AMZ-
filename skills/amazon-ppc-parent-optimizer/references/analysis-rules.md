# Analysis Rules

## 1. Window construction

Use one complete marketplace end date for all windows:

- 30-day: end date minus 29 days through end date
- 14-day: end date minus 13 days through end date
- 7-day: end date minus 6 days through end date

Calculate daily sales, units, orders, ad spend, and gross profit for comparisons. Express recent pace changes as `7-day daily rate / 14-day daily rate - 1` and use 30 days as the stability baseline.

## 2. Core calculations

- Natural orders estimate = total orders - advertising orders, only when both fields share the same attribution and order-item grain.
- TACOS = advertising spend / total sales.
- ACOS = advertising spend / advertising sales.
- Advertising CVR = advertising orders / advertising clicks.
- Target CPC = target ACOS x advertising average order value x advertising CVR.
- Pre-ad contribution margin estimate = (gross profit + advertising spend) / total sales, when the profit report includes advertising spend.

Do not convert missing or invalid ACOS values into zero. Distinguish no advertising sales from efficient advertising.

## 3. Scope and attribution

Product reports answer which child generated sales, profit, and inventory movement. Advertising reports answer which advertising entity spent and converted, and may include halo sales for other ASINs. Keep both views and explain differences.

Search-term filters may describe an advertised product, an ad group containing the product, or attributed purchases depending on the live report. Do not claim child-specific search-term causality unless the returned fields prove the relationship.

## 4. Cross-window evidence

Use these patterns as decision guidance, not universal hard thresholds:

- Good 30/14/7 performance: protect; consider modest expansion if budget limited and inventory/profit allow.
- Good 30 days, poor 14 and 7 days: recent deterioration; reduce modestly or observe based on sample size.
- Poor 30 days, good 14 and 7 days: recovering; avoid aggressive cuts.
- Poor across all windows: reduce, restructure, or nominate for pause/negative action.
- High spend with no orders: compare spend with acceptable acquisition cost and historical CVR before acting.

Give more weight to 7-day data only when it has a meaningful click, order, or spend sample. Otherwise retain the 30/14-day conclusion.

## 5. Child-ASIN economics

Classify each child by role:

- advertising-dependent volume driver;
- naturally converting child;
- high-margin expansion candidate;
- inventory-aging child;
- low-margin child requiring a stricter ACOS ceiling.

Do not use a parent target ACOS that exceeds a child's sustainable pre-ad contribution margin. For low-margin children, recommend a lower child target or a controlled discovery budget.

If a child has strong natural sales and almost no advertising, consider an isolated low-budget campaign so incremental orders can be measured without contaminating the main child's campaigns.

## 6. Inventory and profit constraints

- Low days of supply: reduce promotion intensity or protect only the highest-value traffic.
- Excess days of supply or aging inventory: permit measured growth, but do not buy unprofitable sales merely to reduce stock.
- A TACOS target is a ceiling, not a spending quota. Do not deliberately spend up to it when gross margin is already weak.
- Recent negative gross profit requires immediate diagnosis of ad spend, refunds, price, and product costs before budget expansion.

## 7. Bid, placement, and budget changes

- Enforce the user's per-change percentage ceiling using the actual current value. Round inward so rounding never exceeds the limit.
- Change one dominant cause when possible; simultaneous base-bid and placement reductions can compound more than expected.
- Increase budgets only for profitable or strategically justified entities that are actually budget constrained.
- Placement changes require placement-level evidence. Preserve effective placements and reduce wasteful placements rather than applying a uniform adjustment.
- Avoid adding negatives when the same term converts elsewhere, the sample is below acceptable acquisition cost, or the report is truncated.

## 8. Data-quality disclosures

State:

- marketplace timezone and exact dates;
- whether the current day was excluded;
- unavailable fields such as Sessions or Unit Session Percentage;
- report row limits and truncation;
- attribution or grain mismatches;
- permission failures and fallback sources.
