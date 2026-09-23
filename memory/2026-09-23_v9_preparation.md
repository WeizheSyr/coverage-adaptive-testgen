# V9 prospective candidate and CoverUp comparison preparation

User objective remains coverage superiority over native CoverUp; coverage superiority
against legacy is not required. Legacy remains an original-code/branch reduction
and efficiency comparator. Keep >=10% original branch exposure reduction.

New opt-in candidate a2c8060 already passed 559 tests/3 optional historical skips.
V9 fixes the six existing development modules and five repeats, changing only
format_repair_policy=compact_on_truncation. Thirty NEW adaptive IDs; all thirty
historical native endpoints reused explicitly as known development data. No
fresh-confirmation claim. Generation IDs, caps and source/environment identities
are fixed in configs/module-elimination-dev-v9{-design,}.json.

New pure paired_bounds.py and scripts/compare-paired-coverage.py implement the
prospective conservative validity contract. Both coverage lower bounds must be
strictly positive, all adaptive endpoints valid; only structured native skips
with complete evidence currently qualify for [0,1]. Infrastructure/missing data
remain unresolved. Old V8/native all-valid gate remains unresolved unchanged.

New scripts/evaluate-adaptive-branch-gates.py evaluates the actual adaptive-only
sample without fabricating Full/legacy runs. It checks raw request attribution,
original branch coordinates, source+anchor union and full target retention, with
zero-opportunity modules contributing zero to the fixed module mean.

New scripts/run-paired-adaptive.py verifies a clean generation runtime, fresh
source/environment fingerprints, prospective evidence hashes, canonical existing
ledger/signature/prices/headroom, no prior candidate usage, and holds a launch lock
through one FIFO4 subprocess. It writes full manifest/runtime/order/ledger receipt
before any request. --check-only is offline. The separately frozen watcher is
artifacts/module-elimination-v9-launch/analyze_when_done.py.

Root preflight root-final passed six original-source canonical cells (24 empty/import
executions), six initial payloads and unchanged environments, source and budget.
A pair metadata schema normalization was then made; root-final-v2 reruns the same
preflight on the exact final draft. Child blocked Bubblewrap and initial API-name
typo logs are retained; neither called the model.

Status: no V9 API yet; final analysis review, full clean-worktree checks and analysis
freeze remain before launch. All old outputs/paper data preserved. Fresh validation
and formal protocol not sealed. Use the same USD200 ledger; no campaign migration.

Root-final-v2 preflight passed all six cells/6 payloads and all identities/headroom.
Initial analysis freeze4b25087 fullcheck ran639passed/4optional skips/4setup errors:
COVERUP_TEST_RECEIPT was omitted for the detached worktree. Evidence preserved
in artifacts/verification/paired-analysis-v9/attempt-1.json. Final check must use
absolute main artifacts/baselines/coverup-historical/source-receipt.json.

Before API, review found prospective genuine adaptive-empty suites needed explicit
checkpoint empty-inventory proof because frozen engine does not emit empty final
replays. Core/loader policy is being completed without invented replay records.
Exact fraction branch threshold checks are also retained at comparison level.

Empty-inventory policy and exact-fraction threshold fixes settled: 41 core +16
branch +20 loader tests pass. Explicit policy is now in the V9 design and protocol
document, requiring final preflight hash refresh. No generation policy change
and no candidate API. Final clean-worktree check uses explicit CoverUp receipt.

Final sourcefreeze f0bcba4 passes662tests/4optionalhistoryskips108.02s, Ruff/mypy49.
Root final-v3 preflight passes6cells/6payloads;1685analysis/evidence files sealed
and --check-only passes. Actual launch is next; consult receipt/completed/live
process, never infer active API from a plan. All source fixes are prospective.

LAUNCHED: protocol0d3cbc0 pushed/remoteverified. Wrapper74151 PID2898 launchesFIFO
generatorPID2951, watcher36451 PID2906 active. Firstheartbeat30registered,4checkpoint,
4pendingrequests provesactualAPI. Single canonicalledger; no comparativeinterim
inspection. Startedreceipt recordsidentities; all30analysis automatic. No fresh
validation/formal launch. Preserve current frozen protocol/doc/designbytes.
