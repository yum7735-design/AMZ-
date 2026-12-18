# Execution Safety

## Before mutation

1. Confirm the user authorized execution, not just analysis.
2. Re-read the authorized advertising store/Profile ID and every exact entity ID.
3. Re-read the current values immediately before writing.
4. Retrieve the live schema for every write and verification tool in the same task.
5. Compare requested changes with bid, budget, entity-scope, and daily-total limits.
6. Preserve paused or archived entities unless the change list explicitly includes them.

## Batch writes

Batch only entities using the same live contract. Submit each approved write once. Inspect every item for its own success or error code; an overall success envelope is insufficient.

Do not automatically synchronize timing-strategy base values. Pass base-value fields only when the user explicitly requests that separate action.

When modifying placement bidding, include only approved placement fields. Do not send video creative adjustments for ordinary placement changes.

## New SP campaigns

Use the live schemas and verify each stage:

1. Create campaign with explicit marketplace, country, daily budget, state, start time, and bidding strategy.
2. Capture the returned Campaign ID.
3. Create the ad group with an explicit default bid and capture the Ad Group ID.
4. Create the advertised product using Seller SKU for seller accounts when required. Confirm the resolved ASIN.
5. Create approved keywords or targets with exact IDs, match type, state, and bid.
6. Read back campaign budget/state, ad group/default bid, advertised SKU/ASIN, and every keyword/target.

If a performance report initially omits a new zero-impression entity, distinguish propagation delay from failure. Use the creation response plus any exact entity read available; do not recreate it merely to force visibility.

## Failure handling

- Approval reference: report pending and query approval status.
- Timeout after write: read by exact stable ID before considering any retry.
- Partial batch: never resend successful items; rebuild only proven failures.
- Schema or identity mismatch: stop without guessing.
- Verification mismatch: report server-accepted versus verified state separately.

The execution record must include original value, requested value, actual returned value, entity ID, result, verification state, and execution time.
