# Formal auxiliary baseline readiness at v5

Read-only review, 2026-09-23. No API calls, runtime/configuration changes, experiment execution or frozen-worktree edits. The historical development evidence at `a506148` and the common-provider/canonical runtime `91845ac` are distinct provenance layers; historical passing baselines do not establish canonical-v2 formal readiness.

## Decision

The components are reusable, but the proposed auxiliary matrix is **not ready to launch unchanged**. The main concrete gaps are an explicit canonical final-evaluation/reporting bridge for CoverUp, project-specific baseline environment proof, and a frozen complete expected matrix with the formal 12-call limits. These can be closed with offline fixtures/preflight before spending on the proposed 24 CoverUp runs.

`docs/formal-protocol-options-v3.md` proposes 480 total runs: 288 core, 48 history, 24 native-support, 48 demand/hybrid, 48 traditional-dependency/LLMLingua, and 24 CoverUp. Pynguin is a separate unpaid diagnostic. Those are planning counts, not runnable/frozen matrices. `configs/formal-protocol.json` still describes the old planning-only full-grid design and carries `dry_run_only`; it is not the new 480-run implementation. Budget snapshots in the options document predate subsequent pilots and must be recomputed from the canonical ledger before freezing any plan.

## CoverUp: reusable native algorithm, missing canonical formal wrapper

Verified implementation paths:

- `baselines/coverup.py::run_coverup` checks the historical upstream receipt and installed Python-source hashes for commit `130238ebedff38c7671a4a7d47fbea942f13b527`. Three passes accumulate one suite; they are not three independent repeats. The worker uses upstream candidate acceptance and tool behavior.
- `baselines/coverup_worker.py` adapts only transport and native test dispatch, fixes the Luna model metadata, disables runtime dependency installation, and keeps provider credentials out of worker/test environments.
- `baselines/coverup_sandbox.py` runs the original native SlipCover/pytest commands under Bubblewrap with project/tests read-only and network isolation. The main adapter verifies project hashes before/after. It deliberately does not substitute the shared Runner's acceptance algorithm.
- The broker creates the trusted model through `load_campaign` using the required absolute main campaign path. `ledger.configure_run` applies USD/call/token/wall limits; distinct logical native requests use distinct purpose IDs, including repeated prompts in later passes. Bounded API transport retries remain in the canonical model ledger.
- Opt-in `tests/test_coverup_integration.py` covers the actual upstream algorithm with an offline fake broker, native sandbox isolation and budget refusal. Its opt-in status matters: a default full test run may skip these checks. Historical source/environment reconstruction and pilot evidence remain valid for that historical runtime.

Concrete gaps before formal CoverUp cells:

1. **Canonical replay is not inside `run_coverup`.** Its `adaptation-result.json` explicitly points to native metrics and separately generated tests. It has no canonical `initial_coverage`, final `coverage`, shared stability result or `measurement_schema`. The historical `shared-final-evaluation.json` was a separately orchestrated artifact. Native SlipCover coverage must not be treated as canonical-source-v2. Use a frozen `91845ac` Runner in the same SUT evaluation interpreter as every competing arm: empty/common initial suite, then complete generated suite through `stable_suite`; require equal universes, original hashes and canonical schema. Preserve native acceptance/checkpoints separately. A failing/skipped/unstable final suite remains an explicit invalid baseline result, not selectively salvaged tests unless that salvage policy was frozen beforehand.
2. **Result/report schema bridge is absent.** `evaluation/report.py` aggregates the main generation-result shape and expected run IDs. CoverUp produces `adaptation-result.json`; the adapter does not create a GenerationRun checkpoint. Add a truthful baseline result adapter or a separate paired reporter with complete expected cells; do not invent generation fingerprints/checkpoints. Keep native and canonical timings/provenance separate and retain timeout/budget/provider failures.
3. **Per-run calls currently default to 20, formal proposal requires 12.** Set `--max-calls 12`, `$0.15`, token/output/wall bounds explicitly in every CoverUp formal cell. `configs/baselines/coverup-luna-adapted.json` is an older descriptive receipt with stale evaluation commit/status, not an authoritative current launch plan.
4. **Prepared project environments are not proven for the proposed eight-module subset.** The CoverUp interpreter must contain compatible upstream dependencies plus each SUT's actual dependencies; the core SUT interpreter used for canonical replay is separate. Receipt/hash checking proves upstream source identity, not all chosen modules import successfully. Preflight both native import/acceptance and shared canonical replay on the exact frozen subset. Passing the previous small project smoke is insufficient.

Do not launch through `benchmarks/baselines.py::coverup_command` alone: it is documented as command construction only and includes historical `--install-missing-modules`. The paid formal path should use the audited broker adapter with runtime installation disabled and the one canonical campaign.

Method label: **historical upstream CoverUp algorithm with Luna transport/sandbox/environment adaptation**. It is not a strict historical GPT-4o result reproduction. The common v5 static-provider fix belongs to the controlled harness and does not replace CoverUp's own native dependency method.

## Other auxiliary arms

| Arm | Verified reuse path | Formal gate or limitation |
| --- | --- | --- |
| Traditional dependency view | `analysis/source.py::dependency_slice`, routed by `context/views.py` through the same GenerationRun and original-source Runner | Freeze `strategy=dependency` and its actual conservative flow-insensitive behavior. It roots effects/returns and may fall back for unsupported Python; do not label it a generally sound minimal slice. Same canonical execution schema is inherited when run at the new freeze. |
| LLMLingua2 | `context/compression.py`: real model, immutable 40-character revision, local-only model configuration, subprocess input/output hash checks; engine compresses a prompt view and still executes original SUT | Pin exact compressor environment/checkpoint and runtime fields in all cells. Offline real-compressor smoke must be enabled, not merely protocol/mock tests. Preserve compression wall time and complete sent-input measurements; do not infer savings from source bytes alone. |
| History retain/reset | Existing GenerationRun configuration and shared Runner | Reuse core reset cells once; supplementary retain cells need separate complete IDs. History calibration experiments are distinct from an independent generation repeat. |
| Native support | Engine `support_policy=native` versus `shared_full` | Auxiliary source/support changes are intentionally a different factor. Keep provider/source/history settings fixed and report actual sent maps. Do not credit support removal as source statement deletion. |
| Demand/hybrid dependencies | `StaticDependencyProvider.provide`, engine tool handling and canonical model ledger | Every tool-followup HTTP request consumes the same formal call cap. v5 wildcard/assignment correctness fix must be shared consistently across all controlled arms; unknown/project-external bindings stay explicit. |
| Pynguin | `execution/external.py::PynguinRunner` provides isolated generation, wall cleanup and separate `Runner.stable_suite` remeasurement | Explicitly set `validation_python` to the common project SUT environment; standalone generator interpreter is not the comparison denominator. Pin generator version/environment/seed/time and preserve no-tests/setup/xfail/skipped failures. Current Runner supplies canonical-v2 when imported from the new freeze, but repeat project preflight is still needed. |

## Coverage and matrix requirements common to all arms

The repaired Runner computes its original-source universe before tests with source-declared compiler flags and fixed exclusions, then maps runtime hits into that universe. Historical a506148 baseline metrics do not gain this property by relabeling them. Fresh generation under the final freeze or explicit derived offline remeasurement must retain original generation provenance and separately identify evaluation provenance.

For the planned 24 CoverUp cells, freeze exactly eight predetermined modules × three independent repeats. The three native passes occur **inside** each cell. For the 48 traditional/LLMLingua cells, freeze eight × two named methods × three repeats. Record the full expected matrix before launch, include failures/missing tasks, and reuse existing common cells by reference rather than treating them as new repeats. Pynguin's eight × three seeds belongs to a separate expected diagnostic matrix.

All paid arms must use the main absolute `configs/campaign.json` and existing shared `artifacts/api-budget.json`: $200 cumulative, 10,000 HTTP attempts, with unknown reservations retained. No separate baseline ledger or copied worktree-relative campaign is justified. Call capacity, retry/tool usage and actual cumulative occupancy—not only USD—must fit the final matrix. This review does not refresh or reserve live budget while v5 is running.

## Minimal offline closure before formal freeze

1. Freeze the exact eight-module auxiliary subset and enumerate expected cells/limits; check both generation and evaluation environment receipts.
2. Run opt-in upstream fake-broker integration under the intended adapter freeze, then a multiline-annotation SUT through native generation/acceptance and canonical empty/final stable replay. This directly guards the previously observed universe drift.
3. Test the baseline reporting bridge on success, budget stop with an accepted partial suite, no tests, timeout and failed stable replay; prove original artifacts and ledger records remain distinct and expected cells remain visible.
4. Execute real LLMLingua and Pynguin offline smoke under their pinned environments with canonical evaluation. Record skipped optional checks as unverified, not passed.

No additional algorithm change is required by this audit. The bridge, explicit bounds and exact-environment evidence are the remaining work needed to turn reusable historical baseline components into a reviewable canonical formal protocol.

## Subsequent closure evidence

The canonical replay/report bridge now exists and has been exercised on the
preserved eight-file native suite; see `docs/coverup-canonical-replay.md`.
Native unavailable candidate observations are NA, with file counts separate.
Evaluator tools `470e09b` passed306 tests/3 artifact-only skips with canonical
and upstream integration enabled. The new `adaptive-coverup-formal-v5` Conda
clone preserves all61 native package versions, adds nine verified selected-module
runtime requirements, passes pip check, all8 sandbox import checks, and4 actual
upstream integration tests. See `env-locks/coverup-formal-v5/`.
The fixed480-cell draft and8-module selection now exist; method lock, final
statistical protocol and external launch freeze remain pending. These later
checks close specific readiness gaps above, not formal performance evaluation.
