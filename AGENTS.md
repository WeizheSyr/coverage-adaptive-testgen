# Workspace Guide

Read memory/memory.md before working. Development specification: docs/REDEVELOPMENT_PLAN.md; progress: task_plan.md and docs/IMPLEMENTATION_STATUS.md. Parent workspace records provide historical context, but the package must run independently.

- This is an independent Git repository. Use explicit repository roots.
- User configured origin as git@github.com:WeizheSyr/coverage-adaptive-testgen.git. Use this remote for authorized pushes; do not change it without instruction.
- Use Conda for Python environments; maintain environment.yml and env-locks/; rebuild with scripts/rebuild-env.sh.
- Method redesign is allowed. Preserve original-program execution, stable coverage coordinates and independent result aggregation.
- Preserve historical outputs and adjacent reference repositories.
- Update this guide and memory after meaningful changes. Use subagents for useful independent work with non-overlapping ownership.

## Commands and invariants

- Development: `conda run -n adaptive-testgen bash scripts/check.sh`. Rebuild: `bash scripts/rebuild-env.sh <new-env-name>`.
- API implementation/pilot budget authorized: $200 cumulative, gpt-6-luna. Use one durable shared ledger, account unknown requests conservatively; never put keys in artifacts.
- Candidate code uses the fail-closed Bubblewrap runner. trusted-process is for hand-authored diagnostics only, never generated tests.
- Preserve independent initial/candidate/accepted measurements and final whole-suite replay.

## Formal648 analysis and sealing

Formal paired v1 is sealed at `artifacts/formal-paired-protocol-v1-seal/seal.json`
under clean runtime3c8e431; generation is not started. Read
`docs/formal-paired-v1-sealed.md` before continuing. Preserve that frozen worktree
and seal; current main can advance in documentation without changing its runtime.

New formal launches use `configs/campaign-formal-paired-v1.json`: administrative
20k-call/200M-token ceilings, same canonical ledger and original USD200 limit.
Verify the migration chain to immutable `configs/campaign.json`; never reset the
ledger or discard unknown reservations. See memory/2026-09-23_formal_campaign_revision.md.

The new formal path uses `analyze-formal-paired.py`, the raw576 normalizer,
primary72 paired coverage, and treatment-labelled auxiliary exposure. Existing
Full is callable-focused; whole-module prompt_only remains a separate treatment.
Do not replace unsupported structural mappings with zero deletion.

Use `seal-formal-paired.py` for the new648 contract after final runtime/preflight
and analysis verification. A provisional seal is check-only and must never start
generation. Actual launch rechecks the current SUT source, target hashes, all
sealed evidence and canonical budget before creating a provider. Implementation
verification is not proof that formal outcomes already exist.

Run final provenance checks from a clean frozen worktree. Main-worktree ignored
`src/*.egg-info` can alter child `pip freeze` under `PYTHONPATH=src`; do not weaken
environment equality to compensate. Historical regression tests isolate that
development-only path; preflight and launch retain real environment checks.

## Verified handoff (2026-09-23)

M0–M6 development complete; see docs/IMPLEMENTATION_STATUS.md and docs/release-evidence.json. Runtime a506148 passed159 tests in a rebuilt Conda environment. Preserve pilot c5a4dba and evaluation worktrees for exact historical recovery. Whole CM/PY formal campaign is draft-only,12216 runs/$244.32; do not bypass the current$200 campaign or draft guard.

Terminal provider refusals must not be resent as crash recovery. Derived offline results preserve original generator fingerprints and separate evaluation provenance. Never combine missing tasks with successful-only tables; supply expected matrices. Historical pilot wall scope differs from current code; incomparable proxies stay out of time comparisons.

## Active code-elimination revision

Branch feat/code-elimination-v2 compares full/cfg/legacy_backward/adaptive. The
legacy baseline is a disclosed controlled v3 backward-pruning adaptation; v4 weak
closure is not representative of all historical code elimination. Read
docs/legacy-comparison-audit.md before describing the old method.
For source-elimination comparisons use support_policy=shared_full so support and
full-target dependency summaries are common; quantify auxiliary savings separately.
Only actual sent contexts count toward realized reduction. Plans and gates are in
docs/module-elimination-v2-protocol.md; preserve every offline/pilot iteration.

V2 actual input increased despite local source savings. Current v3 protocol is
docs/module-elimination-v3-protocol.md; do not describe development iterations as
confirmation. Compact target coordinates and dependency docstring filtering are
common auxiliary changes, separately accounted from original-statement deletion.
Use canonical-source-v2 original-source compilation for new measurements. Legacy
denominator migration is explicit via scripts/remeasure-canonical.py and preserves
all raw generation records; never relax strict finalization or overwrite results.

Historical development runtime:20bbfb6 (v4), frozen under artifacts/worktrees/elimination-dev-v4;
243tests pass/7optional skips. Its60-run matrix uses concurrency1 and fixed hashed
module/repeat/method order. V3 input gate failed even with favorable unknown-usage
bounds; preserve this result. Use scripts/evaluate-elimination-gates.py with the
exact report ledger snapshot. Shorter source/proposal_used is not itself code
elimination: classify positive original-statement deletion separately from
format/comment-only shortening. Formal sample/preflight artifacts are preparatory;
held-out and formal paid generation have not started.

V4 is complete and its primary input gate failed; see
docs/module-elimination-v4-decision.md. V5 is a prospective common dependency
evidence correction (wildcard bindings and exact assignment expressions), not a
new source-elimination algorithm. Keep all arms on the same provider. Neither
retained-reference filtering nor last-repair-only history is part of v5; offline
audits found no useful removal or loss of earlier observed behavior. Freeze and
verify new runtime before running configs/module-elimination-dev-v5.json.

V5 frozen91845ac completed60 development runs; independent audit passes input,
coverage tolerance and actual-source gates. See docs/module-elimination-v5-decision.md.
Held-out validation now runs unchanged91845ac using the new heldout-v5 protocol
(commit1ea7f02); never tune on it and still call it untouched confirmation. Keep
the original three source-selected modules, all60cells and thresholds. Formal480
proposal remains guarded pending final protocol/runtime/analysis freeze.

Final formal tooling candidate is4b67097 in artifacts/worktrees/formal-runtime-v5-r2
(353tests/3optional skips). Generation method files remain91845ac byte-for-byte.
Use configs/formal-candidate-v5-r2 for the corrected common Thonny environments;
all56execution and96initialpayload checks pass. Olddrafts/environments stay
preserved. Seal only with all60originalheldout IDs and exactmethod/protocol/
analysis/evidence hashes; use scripts/seal-formal-protocol.py. Formal paid work
is not launched by preparatory checks or by protocol sealing.

V5 heldout60 is complete and FAILED coverage and actualcodeelimination gates.
Read docs/module-elimination-heldout-v5-decision.md before further work. No seal.
Alladaptive sentheldout views deletezerooriginalstatementheads; do not attribute
inputpass to elimination. Subsequent tuning onthese6modules is development.

V6 implementation now passes387tests (no skips), Ruff and mypy46srcfiles.
See docs/module-elimination-v6-protocol.md and configs/module-elimination-dev-v6.json.
Common passing-test-subset admission preservesrawcandidatevalidity, executes
selectedsubsetafresh and stablewhole-suite replay beforecoverageadmission.
Adaptive usescriterion/control/lexicalevidence +ASTorigins; requirepositive
originalstatementdeletion ANDtoken saving, preservetargets/docstrings, fallback
onunresolvedpositivedestinations. Sixpreviousmodules aredevelopment,120runs
launched frozen8f8f0a4 after final6/24preflight; never resume frommutablemain.
Use artifacts/worktrees/elimination-dev-v6 and mainabsolute configs/campaign.json.
FormalV5tooling proofs cannotbe relabelled asV6. Source-only nextvalidation
selection isfixedinconfigs/module-elimination-validation-selection-v6.json.

FormalV6candidate docs/formal-protocol-v6.md remainsguarded, notsealed.
Fresh32cells/56executions and96payloadchecks pass underfrozen8f8runtime.
Useexplicit --method-commit whensealing andnewdecisionevidencecontract in
docs/formal-sealing.md: actualall60validationresults mustmatchcleanmethod
provenance andprospectivematrix, analysis/gateIDs/hashes.18focusedtests and
independentreview verifiedoldV5-to-V6 relabellingisrejected.

V6 development120 completed and fails input/source gates; no validation or seal.
Corrected report artifacts/reports/module-elimination-dev-v6-corrected uses
frozen8f8 source policies with a separately hashed analysis-only context resolver.
All784requests/416sentcontexts attributed; source reduction8.2814%stillfails.
V7 development edge-specific evidence plus common postgain originaltargetanchors
passes428tests/no skips,Ruff,mypy46files. See docs/adaptive-v7-design.md; noV7
paidpilot/freeze yet. Anchors count toward targetcode exposure and completeinput;
source+anchor headunion must deduplicate. Source-only savings are not fullcost.
Repeated identical prompts require corroborating eventtime/callordinal attribution;
resolved matches retain exact_unique with explicit match_resolution provenance.

V7 prospective development protocol/config now prepared, frozen adca601; final
12execution/24payload preflight passes. Follow memory current header for launch
state. Unchanged gates and code+anchor union exposure required.

V7 user-requested scheduling amendment: samefrozenadca601/IDs/output resumed
withconcurrency4 after12serialcompleted,1activeinterrupted atzero pendingAPI.
See docs/module-elimination-v7-concurrency-amendment.md andtransitionreceipt.
Disclosemixedschedule; no uniform-walltime claim. Use one sharedlauncher only.

V7 latestlauncher is explicitFIFO TPMadapter scripts/run-fair-batch.py; frozen
adca601 generation source alone doesnotidentify scheduling. Bindlauncherreceipt
and bothschedulingtransitionrecords inreports; see latestmemoryheader.

V7 final120 failsinput/source gates; read docs/module-elimination-v7-decision.md.
119valid/1unstableCFG, strictCFGcoverageNA; no freshvalidation/formalseal.
Keep failedresults andall3schedulephases. V8renderer repair andofflinehistory
opportunity aredevelopment only until newfreeze/protocol/tests/liveevidence.

V8 criterion-predicate renderer now verified447tests/no skips, Ruff/mypy; see
memory/2026-09-23_v8_renderer.md. It is offline development, not a frozen paidmethod.
Synthetic omittedbranch comments count in tokens and have no original-head credit.
Criterion-group scheduling is still an offline hypothesis; preserve complete
coverage universe, shared selection policy and rotation provenance if implemented.

V8 common dependency compaction records dependencies.encoding=compact_json_v1;
historical unversioned contexts use spaced_json_v1. Preserve both exact audit
formats. Decomposition includes explicit synthetic annotation costs (R/F/G/E).
Never mutate tracked files during provenance-sensitive fullchecks; use frozenworktree.

Latest user requirement: branch-count reduction before/after context elimination
is a primary problem-size metric. Modest token savings need not veto effectiveness;
report actual token/call/cost outcomes separately. Define original-branch exposure,
source+anchor union, and requested-target retention before V8 paidlaunch. Historical
gates remain historical; read memory/2026-09-23_branch_problem_size_requirement.md.

V8 branch_focus is opt-in, reset-only, shared across allarms; default config_dict
omits all_remaining to preserve historical runIDs. Explicit context rounds and
coverage snapshots are authoritative for rotation audits. Archive reset sessions;
keep global budgets and universe unchanged. User confirmed prospective branch
reduction>=10%, source+anchor original alternative exposure with fixedmodulemacro,
no-opportunity contribution0 and 100%requestedbranch evidence retention. See
memory/2026-09-23_v8_branch_focus.md and prospective V8 protocol. No paidlaunch yet.

V8 development120 launchedb772847 with uniformFIFO4; prospective10%branch gate
andanalysisb0bf8af. See latestmemory and artifacts/v8-launch receipts. Single
launcher only; actualpaidstate in frozenworktree, nevermutablemain. Analyze all
120 before deciding nextmethod/freshvalidation. Historicalgates remainunchanged.

V8 all120 completed: originalbranch17.518% passes10%, but2full+1legacy Ansible
invalidfinals leavecoverageunresolved; nofreshvalidation/formalseal. Fivefalse
ambiguouscontexts haveaudit-onlyfix; correctedreport separatelyidentified. Read
latestmemory forcompletion/correctionreceipt andnextcommonstabilitywork.

V8 correctedanalysis verified: attributionPASS/branch17.518%PASS, overallcoverage
unresolved. NativeCoverUp isNOT Full; onlyhistoricalsinglecodetimingnativepilot
exists, notmatchedV8comparison. Diagnose commonreliability beforefreshvalidation;
newmeasurement/recoverypolicies requireprospectivefreeze, retainhistoricalinvalids.

Latestuserobjective: coverage shouldexceedCoverUp; beatinglegacycoverage isnot
required. Prioritize matchednativeCoverUp comparison; Full≠CoverUp. Preserve10%
branchgoal andhistoricalfailures. See newrepo memory/2026-09-23_coverup_primary_objective.md.

MatchednativeCoverUp development usesprospectivelyfrozenconfigs/coverup-matched-v8.json,
oneinjectedFIFOmodelacrossfourbrokers. NeverrunfourindependentliveCLIs/limiters.
Nativeadapter/generationfreeze distinctfromcanonicalV8evaluationb772. Native
source_dir mustpackagefolder, notparentprojectroot. See currentmemory/preflight.

Matchednative30 is launched underclean38f74ec; consult memory/2026-09-23_coverup_matched_launch.md and actual session/receipts. Never launch a duplicate or change its protocol/analysis bytes while active. Canonical evaluation staysfrozenb772; all30terminal before comparison.

Prospective format_repair_policy=compact_on_truncation is opt-in. Generic default
is omitted from config_dict to preserve old IDs; known provider truncation must
not execute a parseable prefix or dispatch incomplete tools. Keep existing repair,
output and global budget limits. Preserve raw metadata on recovery. Other explicit
incomplete reasons terminate without retry. This policy is not adopted by current
V8/native experiments; require new freeze/protocol before live use.

Matchednative30 completed and audited. Originalall-validdecision unresolved from
three explicitnative skip suites; supplementarybounds arepositive butposthoc.
Keep originaldecision/rawsuite intact. Prospectivevaliditycontract and opt-in
truncationcandidate are not adopted by historicalexperiments; freshvalidation and
formal remainunsealed. Use latestmemory and docs/coverup-matched-v8-decision.md.

Future native-coverage comparison contract selected for implementation is
 docs/coverage-validity-contract-proposal.md: complete evidence, all adaptive
endpoints valid, conservatively bounded typed native algorithmic invalids; source/
environment/infrastructure defects still block. Requires new tested prospective
freeze; never reinterpret the historical V8 complete-validity gate as passed.

V9 candidate is adaptive-only against the known complete native30 baseline; its
prospective contract, matrix, new branch gate and launcher are separate from old
four-arm gates. Use scripts/run-paired-adaptive.py with a verified analysis freeze
and same canonical ledger. Do not fabricate Full/legacy rows or rewrite historical
native pair references. See memory/2026-09-23_v9_preparation.md for launch status.

Prompt-only ablation source_presentation=prompt_only retains verbatim original
whole-module Source view at every stage; selected callable remains prompt guidance.
Only adaptive/shared_full supports this opt-in; default serialization unchanged.
Use same-runtime fresh arms and report source+anchors+support original-coordinate
union separately from source-only exposure. Existing Full focuses callable and is
not whole-module prompt_only. See docs/code-elimination-ablation-v1-protocol.md.

Fresh validation uses a single mixed Adaptive/native FIFO4 provider and one
canonical paired-launch lock. Fixed three-module selection is immutable; do not
launch until current development/ablation outcomes and final preflight are reviewed.
See configs/fresh-paired-validation-v1-* and latestmemory. Formal scope expansion
preserves all research questions; see docs/formal-paired-scope-plan.md. Any future
administrative call/token revision must version the campaign with the same ledger,
USD ceiling, prices, start times and full history; never apply during a livebatch.
