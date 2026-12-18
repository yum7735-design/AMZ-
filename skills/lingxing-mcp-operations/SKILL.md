---
name: lingxing-mcp-operations
description: Use Lingxing MCP to discover and execute ERP, advertising, inventory, finance, procurement, shipment, and related business operations. Apply when the user asks to query or change Lingxing data; use the live tool schema and approval flow rather than memorized fields. Do not use for general Amazon research outside Lingxing.
---

# Lingxing MCP Operations

Operate Lingxing through its dynamic MCP catalog. Treat the live catalog and JSON Schema as the execution contract; never invent a tool ID, field, enum, identifier, or call sequence.

## Required routing

1. Call `mcp__lingxing_mcp__help` first, using a narrow business term or likely tool name. Inspect `toolType`, description, and `callChain`.
2. Select the smallest chain that can satisfy the request. Do not load or enumerate the full catalog unless the user explicitly asks for it.
3. Call `mcp__lingxing_mcp__search` for every dynamic business tool that may be executed, including prerequisite and verification tools. A prior task's schema is not authoritative for the current call. `mcp__lingxing_mcp__approval_status` is a fixed approval-query interface: call it directly with an `approval_ref`, not through business-tool discovery or `action`.
4. Build parameters strictly from the returned `inputSchema`, descriptions, examples, and prerequisite results. Then call `mcp__lingxing_mcp__action` with the exact `toolId`.

The mandatory sequence is `help -> search -> action`. If discovery returns several plausible tools, prefer the one whose description, object, time grain, and read/write type match the user's intent. Ask only when the remaining choice would materially change the result.

## Preserve business identity

- Preserve any ID whose live schema type is `string`, or which a tool returns as a string, exactly character for character. Never convert such IDs to numbers, floats, scientific notation, or reformatted text. If the live schema explicitly requires an integer ID, obey that schema instead of forcing it to a string.
- When several fields must identify one business record, copy them from the same returned row. Do not independently mix a store, shipment, SKU, account, supplier, marketplace, or approval model from different records.
- Resolve human names to real Lingxing IDs with read tools. If matches are absent, ambiguous, empty, or conflicting, stop and ask the user to choose or correct the target.
- Preserve source response spelling for opaque IDs and codes. Use display names only for explanation.

## Read operations

Run authorized reads once the scope is sufficiently specific. Follow prerequisite lookups from `callChain`; keep filters stable across pages, advance only the documented pagination field, and deduplicate by a stable business ID when aggregating.

Return the requested answer rather than raw payload dumps. State the filters, date range, shop/warehouse scope, and any truncation or unavailable fields that materially affect interpretation.

## Write operations

Read [references/write-safety.md](references/write-safety.md) before any create, update, submit, close, resume, lock, delete, publish, advertising-budget, payment, or inventory-changing action.

For every write:

1. Execute the documented prerequisite reads and select real records.
2. Derive values supplied by Lingxing only from those results; do not guess defaults.
3. Ensure the user has specified or confirmed the target and consequential values. Their original request counts as confirmation when it states them explicitly. If the live tool description or schema says a value must be confirmed by the caller/user, confirm it even when a prerequisite lookup produced a unique value, unless the original request already stated that same value explicitly.
4. Present a compact confirmation only for missing or ambiguous consequential values, then stop until answered.
5. Execute once. If an approval reference is returned, treat the operation as pending and use `mcp__lingxing_mcp__approval_status` to distinguish approval state, server execution state, final result, and failure.
6. Inspect both envelope status and item-level results. Overall success never proves every row succeeded.
7. Verify the mutation with the documented lookup, using the returned business number or ID and exact-match checks.

## Parameters and results

- Respect required fields, types, enums, patterns, bounds, and `additionalProperties: false`.
- Omit unused optional fields unless the schema or description explicitly requires an empty value. Do not send `null` or empty strings merely to fill the object.
- Preserve decimal amounts in the representation required by the schema, especially when it requests decimal strings.
- Check `success`, `code`, business result fields, and per-item structures such as `apiResult`, `error`, or equivalent arrays.
- Report partial success item by item, with enough identifiers for correction. Never collapse a mixed batch into “successful.”

Read [references/failure-recovery.md](references/failure-recovery.md) for timeout, retry, partial-batch, approval, and post-write verification rules.

## Stop conditions

Do not execute a write when any of these remains unresolved:

- the live schema was not retrieved;
- a required prerequisite or exact business record is missing;
- identity fields come from conflicting records;
- amount, quantity, account, warehouse, shop, date, budget, or destructive scope is ambiguous;
- the user requested only analysis, diagnosis, or a preview;
- authorization or approval is missing;
- the proposed parameters violate the live schema or documented business chain.

Explain the blocker and request only the minimum information needed to continue.

## Boundaries

This is a dynamic router and execution-governance skill, not a static copy of Lingxing's tool schemas. Feishu CLI command names, tokens, permission scopes, and API fields are not Lingxing contracts and must never be transferred into calls.
