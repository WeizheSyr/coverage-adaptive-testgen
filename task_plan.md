# Redevelopment implementation

Objective: implement and verify M0–M6 in `docs/REDEVELOPMENT_PLAN.md` while
preserving prior experiments and the cumulative $200 implementation/pilot ceiling.

- [x] M0 foundation: independent package, Conda locks/rebuild, schemas, CI definition and provenance.
- [x] M1 implementation: original-SUT isolated execution, stable SlipCover targets, final-suite replay and independent aggregation.
- [x] M2 implementation: context/dependency strategies and coverage-adaptive generation/session loop.
- [x] M3 implementation: bounded scheduling, durable budget, atomic resume and injected fault handling.
- [ ] M4 acceptance: integrate/review upstream CoverUp, optional baselines and controlled-history evidence.
- [ ] M5 acceptance: finish primary/extension outcome reconciliation, analysis, failures and budget/repeat recommendation.
- [ ] M6 acceptance: final manual, integrated audit/rebuild and code/artifact freeze.
- [ ] Release closure: reviewed commits/tags, project memory and authorized remote synchronization.

## Current evidence

The earlier clean pilot freeze `c5a4dba` passed 114 tests plus Ruff/mypy. Current
changes require a new integrated verification; completed implementation checkboxes
are not a claim that the final release is frozen.

Benchmark preparation is complete for all 24 CM+PY projects and 509 modules:
pinned original sources, explicit modern environment adaptations, independent
reconstruction, sandbox import probes and matching exact coverage universes.
Frozen environment evidence is `cm-py-environment-verified-v1.json` under
`artifacts/benchmarks/`; compact inventories and locks are tracked.

Formal draft v2 contains 12,216 independent whole-module runs and $244.32 summed
ceilings, with predeclared complex/ordinary/no_callable labels. It has not run and
requires separate authorization. Draft generation and reporting are operational;
18 scoped formal/report tests plus Ruff/mypy passed.

Primary pilot scope is 72 runs (six methods, three projects, four mechanism
variants, three repeats). Extensions add 16 runs. Root is finalizing their actual
outcomes and preserved failures; no aggregate success/performance claim is made
here before that analysis. All live tracks share the canonical campaign ledger.

## Remaining verification order

1. Reconcile all expected pilot/extension tasks, including provider errors and
   offline-recovered results with explicit timing limitations.
2. Finish original/adapted CoverUp and controlled-history evidence review.
3. Produce coverage/cost/validity, repeat uncertainty, curves and recommendations.
4. Run final integrated checks and clean rebuild; audit requirements against
   actual artifacts, update status/memory and freeze verified commits.

## Preserved development caveats

- Initial shell write used the wrong relative prefix and failed before writing;
  corrected without replacing prior files.
- A Conda-local URL in pip freeze was replaced with portable version pins;
  independent reconstruction checks remain required.
- A resume test correctly rejected a concurrent Git change. Frozen rerun passed.
- A mixed frozen-PYTHONPATH/development-test invocation was corrected; verify from
  the intended repository/environment before interpreting a failure.
- Failed environment attempts and historical manifests remain preserved. See
  `docs/benchmarks.md` for their concrete diagnoses and corrected artifact paths.
