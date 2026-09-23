# Formal V6 protocol candidate

Status: unsealed prospective candidate. V6's120-run six-module development is
running; the fixed fresh three-project60-run validation is prepared but not
launched. V5 failed validation remains part of the development record. Method
selection and completed validation evidence are required before an actual seal.
No formal paid generation has started.

## Research questions and treatment

The central mechanism is coverage-adaptive **code elimination**: reconstruct the
source view around remaining original coverage targets after accepted gains,
retaining selected control/data/output evidence and resetting the generation
session. Quantify original-statement deletion and the actual code sent to the
model. Token reductions from dependency formatting, support, history or callable
selection are separately identified.

RQ1 compares full, cfg, controlled legacy_backward and adaptive source views at
identical observed coverage states, and reports what each actually sent during
its own runs. The legacy control ports the historical v3 backward-pruning and
guard-rewriting behavior into the common harness. Its scope is documented in
legacy-comparison-audit.md; it is a controlled algorithm comparison, not a
reproduction of every historical model, harness or aggregate table.

RQ2 asks whether adaptive reduces complete-run provider input while retaining
coverage within the declared practical tolerance. Full is the one primary
reference; cfg and legacy are separately named exploratory comparisons. Actual
input counts include retries, repairs and tool continuations, with cached input
counted once. Source-only local counterfactuals do not stand in for billed input.

RQ3 describes the effects of session history, support, dependency retrieval and
alternative compression on a fixed auxiliary subset. Adapted native CoverUp keeps
its own generation/selection/acceptance loop and receives independent final
canonical evaluation. No auxiliary comparison replaces the primary result.

## Method and runtime identities

Candidate method and complete runtime:
`8f8f0a414efac0f02f94f7eb85b155af86517de6`, clean
`artifacts/worktrees/elimination-dev-v6`. Context reconstruction uses criterion,
control, bounded lexical-definition/effect and output evidence, followed by
structured AST pruning with explicit original statement/guard provenance.
Only positive original-statement deletion with strict source-token saving is
selected. Original docstrings and coverage criteria are retained; unresolved
positive branch destinations force a full-source fallback. Unsupported regions
remain atomic. This is a prompt heuristic, not a semantic-equivalence guarantee.

All controlled engine arms share structured passing-test-subset admission.
Original candidate failures, code and validity remain unchanged in the record.
Only fully passing setup/call/teardown test functions are eligible; a failing,
skipped or xfail parameter excludes its whole function. Imports, helpers,
fixtures and surviving assertions are preserved. The selected subset executes
fresh, then the combined suite must pass at least two stable original-SUT
replays before admission. Raw failed-run coverage never contributes. Report
raw candidate validity and subset admissions separately; whole-test validity
includes teardown. Retained-history rounds after an accepted subset are
refinement, not runtime repair.

V2–V5 failures and V6 development/validation remain distinct records. They are
not pooled into formal inference, and simultaneous changes are not interpreted
as causal version ablations. Original-paper numbers informed trends only.
387 tests pass without skips, with Ruff/mypy46sourcefiles and actual canonical
and native sandbox integration. Tested source/test hashes match the frozen
worktree; sealer/builder scripts outside it are independently hash-bound.

The external receipt binds actual code hashes, prepared source files, installed
Conda environment fingerprints, model settings, budgets, run order, analysis
scripts and this protocol. Tracked metadata does not contain its own future Git
commit hash. Run from the named frozen worktree with its explicit PYTHONPATH and
the main repository's absolute campaign path.

## Fixed sample and matrix

Core: 24 source-selected modules from 12 projects, two modules per project,
12 CM and 12 PY. The source-only selection and eligibility are preserved in
`artifacts/formal-sample-feasibility-v4/selection.json`. All six current development projects and the three newly selected validation
projects are excluded. Five modules meet the frozen complex criterion,
17 are ordinary and two have no callable; the remaining eligible PY population
has no complex modules. This is not a balanced suite-by-complexity design.

Four source strategies × three independent repeats × 24 modules = **288 core
runs**. The fixed eight-module auxiliary subset has four CM and four PY modules
from eight distinct projects, chosen by the recorded source-only hash order.
Additional runs:

| Contrast | Additional cells | Reused original controls |
|---|---:|---|
| Retain versus reset history for full/adaptive | 48 | Core reset cells |
| Native versus shared_full support, adaptive | 24 | Core adaptive/shared_full |
| Demand and hybrid versus prefetch dependencies | 48 | Core adaptive/prefetch |
| Dependency selection and LLMLingua2 | 48 | Core full/adaptive |
| Adapted native CoverUp | 24 | Same subset core controls |
| Total including core | **480** | Reuse does not add independent observations |

`configs/formal-candidate-v6/expected.json` contains every exact config, ID,
source/environment record, reuse mapping and deterministic master order. Its
three planning guards remain true. The sealer creates a new final master without
changing this evidence. Treatment labels inherited from the candidate preserve
run identities; `static_slice` names the configured `dependency` strategy, not a
new undisclosed implementation. The actual pinned LLMLingua model/config is in
the exact row. Pynguin's historical diagnostics stay outside this 480-cell matrix.

The previously verified common Jedi/Parso adaptation in both Thonny harnesses
is retained without original-source changes. The V6 matrix preserves all24source
modules,8auxiliary modules and master ordering positions from V5-r2. A new V6
engine budget label changes456engine IDs; the24native configs/IDs are unchanged
because their own generation algorithm and configuration are unchanged. All
historical candidate manifests and failed environment attempts remain preserved.

## Execution and budget

All generation uses gpt-6-luna, reasoning none, maximum output2048, storefalse.
Normal engine generation uses temperature0; format repair uses temperature0.7,
top_p0.95. Native generation keeps its declared adapter/upstream settings; its
candidate chronology is not fabricated to resemble the engine. Core uses empty
initial suites, reset history, shared_full support and prefetch dependencies.
Ablation rows change only their declared treatment fields.

Each run has 12 HTTP attempts,125000 accounted tokens,USD0.15 and1800 seconds.
Engine stops also include20rounds and5stagnant rounds; native has3passes and its
upstream stopping behavior. Tool/retry calls count against the same run ledger.
This is a fixed-budget utility experiment; the caps do not estimate unlimited
best-achievable coverage. Caps are prospective and unchanged by formal outcomes.

One serial dispatcher follows the frozen SHA256 module/repeat block and
within-block treatment order. Run IDs bind one output directory through a
ledger-adjacent lock/registry. Engine checkpoint recovery preserves identity;
native incomplete runs are retained without automatic uncertain resends.
Refusals, zero-gain, zero-acceptance and infrastructure failures remain in the
expected matrix. No difficult module or completed run is replaced after outcomes.

Summed ceilings: **USD72,5760calls,60million tokens**. The existing
cumulative campaign caps remain USD200/10000calls/100million tokens. Preparation
does not reserve or promise remaining capacity after ongoing pilots. Final sealing
rechecks current ledger headroom,
including unknown reservations. The only campaign is the main absolute
`configs/campaign.json`; no new ledger or budget expansion is implied.

Generated tests execute against original SUT files in Bubblewrap without network
or credentials. Independent stable whole-suite replay supplies final coverage.
Native historical SlipCover remains separate; final native suites are remeasured
with the common canonical-source-v2 evaluator and the corresponding common SUT
environment. Native accepted-file counts and unavailable candidate counts are
reported separately. Cross-harness wall-time scopes stay explicit and descriptive.

## Measurements and analysis

The exact statistical contract is `formal-analysis-protocol-v6.md`, sealed with
`scripts/analyze-formal-core.py`, `scripts/evaluate-elimination-gates.py` and the
context audit/comparison scripts. NumPy2.4.6, PCG64seed20270901 and20000 whole-project
bootstrap draws are fixed. The primary input estimator averages module ratios
within each project, then projects equally. Repeats remain nested in projects.

The joint primary criterion uses the input uncertainty-envelope upper bound<1
and each applicable coverage-difference interval lower bound>-5pp. The5pp margin
is this study's prospective practical tradeoff; it is not a universal accepted
threshold. Strict0pp coverage sensitivity and per-project differences are also
reported. No significant-difference failure is reinterpreted as noninferiority.
Only adaptive/full is confirmatory; secondary comparisons are exploratory.

All input modules remain included. Structural zero-branch denominators are NA,
with costs and line measurements preserved; invalid positive-denominator coverage
is missing evidence and blocks a conclusive claim. Unknown requests have exact
ledger/payload-linked reservation bounds, separately from known billed usage.
Zero full known input makes the primary ratio undefined rather than dropping the
module. Expected IDs, final execution proof, source coordinates, ledger/audit
joins and coverage universes are validated before inference.

Code-elimination mechanism results report original AST statement heads, original
line maps, actually sent target-source tokens and complete request payloads.
Primary formal mechanism weighting uses active requests within modules, then
applicable modules/projects equally; context-instance and unique-state weights
are sensitivity analyses. No-opportunity modules are explicitly counted, and the
all-module sensitivity assigns them zero savings. This prospective formal
weighting is distinct from the development context-instance gate.

## Readiness and archival boundary

Fresh `artifacts/formal-preflight-v6/frozen-v1/preflight-index.json` passes all32
source/harness cells via56executions and binds every480run ID. Fresh
`artifacts/formal-capacity-v6/results.json` passes96/96core initial payloads;
all match V5-final initial messages exactly, and each module's four arms are
identical. Maximum initial reservation is60917tokens/USD0.008382625. Old V5
receipts are preserved rather than relabelled. These checks establish
construction/execution readiness, not formal performance.

The sealer is invoked with explicit full `--method-commit`. It verifies every
validation result's exact config and clean original generator fingerprint,
including source-file hashes, plus the prospective validation matrix and exact
analysis/gate run IDs/provenance. These checks prevent accidental substitution
of an older60-run study under a new method declaration. No seal has been run.

The final seal must preserve the completed held-out decision, preflight failures
and fixes, exact runtime/matrix/analysis hashes, selected controls and expected
cells. Archive subsequent deviations with new identities. Formal generation is
a separate next stage after this protocol is frozen; a sealed protocol alone is
not a completed experiment or a revised manuscript.
