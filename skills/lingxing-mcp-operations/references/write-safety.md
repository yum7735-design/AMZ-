# Write safety and confirmation

Use this reference for every Lingxing write tool.

## Authorization versus confirmation

A user request to create, update, submit, close, resume, delete, publish, or otherwise mutate Lingxing data authorizes that operation within the stated scope. Do not ask a redundant “are you sure?” when the request already names the target and all consequential values.

Ask a compact confirmation when a consequential value is missing, inferred from several candidates, or materially changes money, stock, availability, publication, or external platform state. Consequential values commonly include:

- payment amount, currency, exchange rate, payer, beneficiary account, and approval route;
- advertising profile, marketplace, campaign state, budget, bid, and start/end time;
- warehouse, shop, shipment, SKU/FNSKU, quantity, inventory ownership, and whether stock will be locked;
- records to delete, close, finish, publish, or restore.

When a live tool description or schema explicitly says an amount, account, quantity, target, or other field must be confirmed by the caller/user, perform that confirmation even if prerequisite data yields only one candidate. The original request is sufficient only when it explicitly states the same value and target.

Show the selected business names together with exact IDs where useful, but do not expose secrets. If the user changes a value, rebuild and revalidate the payload against the same freshly retrieved schema.

## Prerequisite reads

Treat `help.callChain` and the selected tool's description as part of its contract. A write can require option lists, preparation data, availability checks, account selection, or approval-context lookup. Complete those reads first and preserve fields from the same source record.

Examples of invariant patterns, not hard-coded universal chains:

- Finance: prepare the payable object, confirm amount and account, resolve the approval model for the actual amount/type, submit, then query the generated funds order and original pool.
- Shipment: resolve warehouse and selectable shipment item, preserve the same row's store/shipment/product identifiers, resolve marketplace identity, check available inventory, confirm quantity and lock behavior, create, then query the returned shipment number.
- Advertising: resolve the authorized profile and marketplace, validate budget/state/times, create, then inspect each API result and query the created campaign when a read tool is available.

Always follow the current catalog if it differs from these patterns.

## Approval

An `approval_ref` means the requested business action is not yet a completed success. Report the pending approval succinctly. Query `approval_status` with the exact reference when checking progress; distinguish user approval, service execution, final business result, rejection, cancellation, and failure.

Do not fabricate approval users, models, or reasons. Do not bypass an approval by switching to a different write tool unless the user explicitly requests a legitimate alternative and the live chain supports it.

## One-write rule

Submit a fully specified write once. Before a second submission, prove the first did not take effect through a read lookup or an unambiguous idempotency mechanism documented by the tool. This is especially important for payments, inventory locks, campaign creation, orders, and batch writes.
