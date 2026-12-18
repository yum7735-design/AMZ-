# Failure recovery and verification

## Classify the outcome

After `action`, separate these states:

1. Request/schema failure: the action was rejected before business processing.
2. Approval pending: an approval reference exists and final execution has not completed.
3. Transport timeout or ambiguous response: completion is unknown.
4. Business failure: the envelope completed but the business result failed.
5. Partial batch: some items succeeded and others failed.
6. Verified success: the write succeeded and the post-write read matches the intended target and values.

Report the actual state. Do not label states 2–5 as success.

## Timeout-safe recovery

On timeout or connection loss after a write may have reached the server:

1. Do not immediately retry.
2. Use the documented read tool to search by the intended stable key, returned/requested business number, exact name plus scope, or other unique combination.
3. If an exact matching result exists, verify its important fields and treat it as the first call's outcome.
4. If no result exists and the tool documents safe retry or idempotency, rebuild from the current schema and retry once.
5. If absence cannot be proven, stop and report the ambiguity.

## Batch results

Inspect each element in business arrays such as `apiResult`, `error`, result lists, or equivalent structures. For every failed item, retain the input identifier and server message. Summarize counts only after item-level inspection.

Do not resend successful items when retrying a partial batch. Build a new payload containing only proven failures, and revalidate it against the current schema.

## Post-write verification

Prefer the verification lookup named by the tool description or `callChain`. Query with the stable ID or business number returned by the write, require an exact match, and compare the consequential fields: target, scope, state, amount/budget, quantity, dates, account, warehouse/shop, and item count as applicable.

If a system has documented propagation delay, distinguish “server accepted” from “visible to all consumers.” Wait or re-query only as supported by the workflow; do not issue a duplicate write to force visibility.

## Diagnostics

For a failure, give:

- tool ID and read/write type;
- stage that failed: discovery, prerequisite, schema validation, approval, execution, item result, or verification;
- relevant server code/message and trace ID when available;
- whether any mutation may have occurred;
- the safest next action.

Never expose credentials, authorization headers, or unrelated tenant data in diagnostics.
