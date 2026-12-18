---
name: amazon-ppc-parent-optimizer
description: Analyze and optimize Amazon PPC for a parent ASIN or product line by comparing 30-, 14-, and 7-day trends, decomposing child-ASIN sales, profit, inventory, natural orders, and advertising conversion, and optionally executing authorized changes through Lingxing MCP. Use for parent/child PPC diagnosis, budget reallocation, bid changes, placement changes, search-term decisions, or child-specific campaign planning. Do not use for general Amazon market research without Lingxing data.
---

# Amazon PPC Parent Optimizer

Optimize toward the product's operating goal, not ACOS in isolation. Preserve sales momentum, natural ranking, profit, and inventory health while moving spend toward verified conversion.

## Required operating pattern

1. Use the `lingxing-mcp-operations` skill for every Lingxing read or write. Follow its live `help -> search -> action` contract and approval rules; never assume a remembered tool schema.
2. Default to analysis only. Execute advertising changes only after the user explicitly authorizes the displayed change list.
3. Use the last complete marketplace day as the common end date unless the user explicitly requests intraday analysis. Build inclusive 30-, 14-, and 7-day windows ending on that date.
4. Compare daily rates across unequal windows. Raw 30/14/7 totals are not directly comparable.
5. Separate product-operating scope from advertising-entity scope. Use product scope for TACOS, profit, natural-order estimates, and child-ASIN economics; use campaign/keyword/target/search-term scope for bid decisions. Explain material attribution differences rather than mixing them.

## Data collection

Resolve the real store SID, advertising Profile ID, marketplace timezone, parent ASIN, child ASINs, and SKUs before analysis.

For each child ASIN and each window, obtain when available:

- sales, units, orders, price, advertising spend/sales/orders, ACOS, TACOS;
- gross profit, gross margin, refunds/returns, fulfillment and product costs;
- FBA fulfillable, reserved, inbound, supply-chain stock, days of supply, stock age, and replenishment recommendation;
- advertised-product impressions, clicks, CTR, CPC, orders, CVR, sales, and ACOS;
- campaign, placement, keyword, target, and search-term performance.

If FBA inventory-detail permission is unavailable, use Lingxing FBA replenishment recommendations and clearly name that source. If Sessions or Unit Session Percentage are unavailable in the live catalog, state the limitation and use advertising CVR only for ad-click conversion; do not present it as listing conversion.

Read [references/analysis-rules.md](references/analysis-rules.md) before calculating recommendations. Read [references/report-template.md](references/report-template.md) when producing the final diagnostic report.

## Decision sequence

1. Confirm the parent-level operating objective and user constraints: target TACOS/ACOS, daily budget ceiling, bid-change ceiling, inventory or profit priorities.
2. Diagnose the parent trend across 30/14/7 days.
3. Diagnose every child independently. Do not apply the parent target ACOS blindly to children with different contribution margins.
4. Identify whether deterioration comes from traffic cost, ad CVR, product conversion, refunds, price changes, placement mix, or spend concentrated on the wrong child.
5. Protect entities that convert consistently across windows. Reduce or observe entities whose recent deterioration is not supported by enough clicks or spend.
6. Reallocate budget before expanding total budget when one child or entity is inefficient and another has better profit or conversion potential.
7. Prefer small reversible changes. Do not pause core campaigns, archive entities, delete campaigns, or add broad negative lists without explicit authorization.

## Execution mode

Before a write, read [references/execution-safety.md](references/execution-safety.md).

Present a compact change list containing exact store/profile, campaign/ad-group/target IDs, original value, proposed value, percentage change, reason, and expected risk. Enforce the user's limits even if a rounded recommendation would exceed them.

After authorization:

- re-read current values and fresh write schemas;
- modify only approved fields and entities;
- inspect envelope and item-level results;
- treat approval references as pending, not successful;
- verify every mutation with an exact-ID read;
- report verified successes, pending propagation, partial failures, and unchanged items separately.

New campaigns require the full verified chain: campaign -> ad group -> advertised product -> targets/keywords -> exact readback. Use Seller SKU, not ASIN, when the live product-ad schema requires SKU.

## Monitoring

Recommend a minimum observation period of seven complete marketplace days after material changes. Define early-stop conditions for profit loss, TACOS breach, inventory risk, or severe conversion collapse. Do not react to a single day unless the user has requested intraday control or the loss/risk is exceptional.
