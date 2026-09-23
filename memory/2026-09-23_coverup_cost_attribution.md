# Local CoverUp cost evidence and attribution

The user asks where token/request savings originate and whether the CoverUp data
are local runs or paper values. Verified directly from local comparison.json,
launch receipt and all native adaptation-result.json files: all30 native cases
were actually run on this host using upstream130238ebedff38c7671a4a7d47fbea942f13b527,
transport/sandbox/budget adaptation38f74ec and canonical evaluatorb772. No CoverUp
paper numbers are used in this comparison. Same Luna none/2048, six modules×five
repeats,28calls/250k tokens/$.25/1800s caps. API decoding repair differences remain
disclosed in docs/coverup-matched-v8-decision.md.

All30 costs include invalid endpoints. Adaptive212calls, knowninput430858+unknown
upper5421; native818calls, knowninput1136765+unknown upper5859. Total input saving
61.621–62.292%; calls74.083% fewer; fee bounds saving41.728–44.353%. Fees adaptive
[.057768305,.059469930], native[.102056615,.103812990]. One unknown request per arm.
These are whole-batch totals, not module-macro efficiency estimates or CI.

Crucial attribution: average input per request is adaptive2032.35–2057.92 vs
native1389.69–1396.85 tokens. Total input saving is principally associated with
fewer requests, not smaller average requests. Adaptive stop counts are14targets
complete,14stagnation,1prompt_rejected,1format_limit. Native25/30 cases make28calls;
24stop BudgetExhausted and6complete (not identical populations). Earlier stopping
is not always coverage completion. The complete method's savings cannot all be
attributed causally to code elimination; native segmentation/tools/pass/repair and
stopping policies differ. Separate original branch exposure evidence remains
17.518%; same-state controlledLegacy25.5208%. Need formal shared-engine ablation
for direct elimination effect; do not conflate cross-system input savings with it.

Evidence: artifacts/reports/coverup-matched-v8/comparison.json (all30usage rows),
artifacts/coverup-matched-v8-launch/{receipt,completed}.json,
artifacts/coverup-matched-v8/*/adaptation-result.json, canonical comparison manifest
for exact adaptive result references, and artifacts/api-calls raw request records.
No new API was required for this audit.
