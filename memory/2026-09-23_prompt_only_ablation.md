# Prompt-only source-presentation ablation requested and implemented

User requests isolating code elimination from prompt guidance. New opt-in
source_presentation=prompt_only retains the exact original whole module at every
stage; active-callable/remaining-target guidance, branch_focus, shared_full support,
prefetch, reset, repair, passing-test salvage, budgets and original-SUT measurement
stay common. Historical default config serialization/run IDs remain unchanged.
Existing Full narrows to active callable and is not this module-wide control.

Prospective guarded design: configs/code-elimination-ablation-v1{,-design}.json,
6 known development modules x 5 repeats x 2 arms = 60 NEW runs on one common frozen
runtime. No V8/V9 adaptive reuse. Only config delta is source_presentation. Formal
same-runtime Full/prompt_only/reconstruct comparison remains planned to separate
scope focusing from within-callable pruning. No automatic ablation victory gate.

Implementation files: generation/engine.py, evaluation/report.py (opt-in variant),
tests/test_prompt_only_ablation.py and two historical serialization fixtures;
new analyzer scripts/analyze-prompt-only-ablation.py with tests. Real replay tests
cover module/callable selection, rotation, same accepted suite/coverage/stopping,
verbatim module preservation and completed-run resume without model calls.
Focused run: 25 passed in20.36s. First attempt exposed an inadequate one-remaining-
branch test fixture; expanded fixture to exercise actual rotation, no runtime
policy change. Analyzer/launcher/full frozen verification/preflight pending.

Source+anchors and source+anchors+shared-support must be separately deduplicated
against original branch coordinates; dependencies may expose additional code and
are not included in these scoped metrics. Never describe them as complete-payload
elimination. All invalid outcomes remain NA; valid empty suite remains zero.
No ablation API has launched. Canonical USD200 campaign/ledger remain unchanged.

## Frozen verification completed before launch

Common runtime302a1deb406397a7f681ee23898e858d06d813bb at clean worktree
artifacts/worktrees/prompt-only-ablation-v1. Full explicit Conda checks passed:
708tests/4optional historical-artifact skips, Ruff and mypy49. Log/receipt under
artifacts/verification/prompt-only-ablation-v1. First shell-start attempt failed
because inherited Windows PATH spaces were unquoted; preserved, corrected and
full second invocation passed (117.59s). No test failure was suppressed.

Final preflight artifacts/code-elimination-ablation-v1-preflight/frozen-v1/result.json:
6canonical cells with2empty+2import replays each,12initialpayloads,140historical
same-state constructions (fixtures only) pass; source/env/universe and non-source
prompt invariance verified. Budgetheadroom full60 verified against canonicalledger.
1389files sealed in artifacts/code-elimination-ablation-v1-launch/analysis-freeze.json.
New launcher check-only precedes any live API. Actual launch state comes from
receipt.json/started.json/completed.json, not this preparatory note.

Independent review closed rawAPI-vs-ledger andsingle-runtime gaps. Analyzer
requires --protocol; unknowninput/output/cost bounded. Context-based stage accounting
uses explicit _context_proxy keys, not falsely precise candidate-stage attribution.
Watcher checks actual launch+FIFO receipts against protocol/hash/runtime/IDs/ledger.
V9 conclusion and ablation plan installed+8filehashverified in Obsidian; stage
artifacts/v9-completed-vault-stage. No historical outcome changed.

## Actual launch

Protocolbe7c677dc93cacf465d22e117321e28a26c06244 pushed+remoteverified. Single
FIFO4 generation session94835 and automaticofflineanalysis session80922 started.
60freshIDs registered; firstverifiedheartbeat4checkpoints/4pendingAPI. receipt,
fifo-receipt,started,analysis-freeze/check-only/logs under
artifacts/code-elimination-ablation-v1-launch. All60 mustfinishbeforecomparison.
Independentpreflight read-onlyreview verified875hashes and rebuiltall140same-state
prompt pairs fromfrozenruntime; noextraSUTexecutions/API. Nointerimoutcomes read.
