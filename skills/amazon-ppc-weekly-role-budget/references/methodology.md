# Weekly Role, TACOS, and Budget Methodology

## Time and attribution

- Use one complete marketplace end date for all windows and compare daily rates across 30/14/7 days.
- Operating reports determine total sales, operating advertising spend, profit, TACOS, and inventory movement.
- Advertised-product reports determine ad impressions, clicks, CTR, CPC, attributed orders, CVR, sales, and ACOS. They may include halo sales.
- Never present advertising CVR as Listing Unit Session Percentage.

## Parent-relative evidence

Calculate each active child's share of parent clicks, advertising orders, total sales, and operating ad spend. Compare child CVR with the parent median among children with usable samples. Also calculate within-parent click/order/sales percentiles, relative price, and 7-day versus 14-day CVR direction.

A normal traffic-driver candidate should have at least 10 clicks and 2 attributed orders in 30 days. A very low-volume parent may use 5 clicks and 1 order, with low confidence.

## Role classification

Use one primary role and a confidence field.

- `引流款`: upper parent-relative click contribution, CVR at or above parent median, material ad-order contribution, and sufficient sample. Low price or high impressions alone are not enough.
- `主销款`: high parent sales/order share with adequate conversion and stable recent pace.
- `利润款`: above-parent economic margin with adequate conversion.
- `自然成交倾向款`: material sales with ad-spend share materially below sales share and low TACOS. Use controlled advertising to test incrementality.
- `低效款`: meaningful clicks/spend with zero or weak conversion and economics above the sustainable ceiling. Diagnose traffic and listing causes before eliminating all traffic.
- Preserve source positioning for `清货款` and `停售`; stopped children receive zero budget. Other insufficient-sample children are `补充/长尾款`.

Keep only a small number of verified traffic-driver children per parent. A traffic-driver may receive a parent-acquisition premium, but never beyond its economic or inventory ceiling.

## Economic ceiling

When reported profit includes advertising cost:

```text
pre-ad contribution margin = (reported profit + operating ad spend) / total sales
economic margin = lower valid value of source margin and pre-ad contribution margin
economic TACOS ceiling = economic margin - minimum retained net margin
```

Suggested retained net margins: ranking 5 points, ranking+profit 8 points, profit 10 points, clearance 3 points. If the ceiling is zero or negative, do not recommend expansion.

## Role-adjusted target TACOS

Start from the positioning target or prior accepted baseline. Apply a clamped conversion adjustment based on child CVR divided by parent median CVR.

- 引流款: roughly 1.20-1.35 times the ordinary sibling target, normally at most +8 points and 30%, always below the economic ceiling.
- 主销款: baseline to +3 points if conversion and pace are stable.
- 利润款: typically reduce 2-5 points or apply a 0.80-0.90 multiplier.
- 自然成交倾向款 and 低效款: use a stricter target.
- Insufficient sample: keep or observe instead of asserting a precise target.

A TACOS target is a ceiling, not a spending quota.

## Target CPC and daily budget

```text
target CPC = target ACOS × advertising AOV × advertising CVR
weighted daily sales = 20% × 30d daily sales + 30% × 14d daily sales + 50% × 7d daily sales
weighted daily clicks = 20% × 30d daily clicks + 30% × 14d daily clicks + 50% × 7d daily clicks
sales-based spend = weighted daily sales × role-adjusted target TACOS
click-capacity spend = weighted daily clicks × target CPC
```

Blend the two estimates, normally weighting sales-based spend more heavily, then apply a modest role-priority factor. Limit week-over-week movement unless evidence and user constraints support more.

Label any traffic-driver premium above direct-sales economics as a parent acquisition allocation. Do not assign all halo sales to the advertised child.

## Inventory guardrails

- Use Lingxing replenishment recommendations if detailed FBA inventory permission is unavailable.
- Low days of supply: protect only the highest-value traffic and reduce expansion.
- Excess or aging stock: allow measured acceleration only when incremental profit remains acceptable.
- Do not expand a high-converting child into a foreseeable stockout that damages parent ranking or variation availability.

## Weekly change triggers

Highlight rather than automatically act when:

- a role changes to or from 引流款/低效款;
- recommended budget changes by at least 15%;
- 7-day CVR differs by at least 20% from 14-day CVR with a meaningful sample;
- TACOS crosses the economic ceiling;
- parent sales pace changes by at least 15%;
- inventory enters stockout or aging risk;
- no-order spend exceeds the acceptable acquisition-cost test.
