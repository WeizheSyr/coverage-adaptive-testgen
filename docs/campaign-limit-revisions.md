# Versioned administrative limits on the same campaign ledger

The user authorized USD200 cumulatively. The initial10,000-call and100M-token
ceilings are administrative guardrails, not permission to discard research cells.
A prospective formal648-run matrix reserves at most7,776calls/81Mtokens/USD97.20,
on top of all prior work; assess live remaining headroom before a future freeze.
No real limit migration has been applied by this change.

`scripts/migrate-campaign-limits.py` previews by default. It may create a new
campaign manifest in the same directory only at an idle boundary. It keeps the
original manifest bytes and resolves exactly the same existing ledger. Only the
call/token ceilings and their ledger signature change; USD200, model, price
snapshot, original campaign start/deadline, every prior request/charge, unknown
reservation and per-run cap remain unchanged. It never creates a new spending
ledger or releases unknown reservations.

Apply holds the paired-launch, native-batch, formal-dispatch and budget transaction
locks, and rejects pending requests. Root must also establish that historical
unlocked direct-CLI batches have terminated; an empty pending set alone does not
prove that a batch is idle. Never apply during the current ablation, and never
resume an old frozen batch against a migrated ledger. Old manifests intentionally
fail their signature check after migration; completed evidence uses its preserved
ledger snapshot. Future launchers must explicitly name the versioned manifest.

Apply persists `ledger-before.json` and `intent.json`, writes/fsyncs the new
manifest, atomically replaces the existing ledger, then publishes `completed.json`.
There is no automatic crash recovery: if interrupted, retain all files, compare the
live ledger with the saved before snapshot and intended limits, and complete or
restore only at an independently verified idle boundary. Do not blindly rerun with
a new path or erase the partially published manifest. The user USD ceiling is
unchanged even in that interval. No API is called by preview or migration.

Verification:12 focused tests plus4 existing runtime tests pass; covers immutable
prior manifest, preserved settled/unknown requests and run limits, old/new signature
behavior, all four lock classes, pending requests, invalid changes and ledger-path
binding. Ruff/mypy pass. Before formal use, extend the legacy formal validator's
hard-coded capacity guard to accept a verified revision receipt; this tool alone
does not make that old480-cell sealer compatible with the new648-cell protocol.
