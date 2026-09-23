# Same-ledger administrative revision applied

The original 10,000-call ceiling leaves only3,798 calls after6,202 historical
calls, below the formal648 worst-case7,776. Under the user's existing autonomous
project authority and unchanged cumulativeUSD200 authorization, the previously
tested administrative-only migration was applied at idle using frozen
`artifacts/worktrees/formal-paired-tooling-v1/scripts/migrate-campaign-limits.py`.

- New versioned manifest: `configs/campaign-formal-paired-v1.json`.
- Canonical ledger remains `artifacts/api-budget.json`.
- Calls20,000; tokens200,000,000; USD200; original30-day limit/start retained.
- Original `configs/campaign.json` bytes unchanged, SHA
  `9bcc96c1e5fe69105b62d58c007f81f900c6c4c68ccf6efe1e8fef8f95bbda28`.
- Receipts: `artifacts/formal-paired-preparation/campaign-limit-revision-v1/`
  (`ledger-before.json`, `intent.json`, `completed.json`, `verified.json`).
- Independent frozen revision verification passed: all6,202 requests and882
  registered runs preserved;45unknown calls remain reserved.
- KnownUSD1.879594115 +reservedUSD0.069362;18,012,026 accounted tokens unchanged.
- Ledger before SHA `fcfad2bf7d34c28e04905b76f03ee7f69551e99ad00b9dbfa73c98f0e0c0fbe5`;
  after `c8e58a1347ff650cbf965af94a18c25490ba85905c73c900424b4c8221870634`.
- API0. No paid batch, generation restart or formal launch occurred.

New launches must use the new manifest and verify its chain back to the original.
Historical immutable reports keep their original ledger snapshots; do not rewrite
them. The revision does not authorize a new dollar budget or prove final protocol
readiness. Launcher still checks pending requests, live headroom and expiry.
