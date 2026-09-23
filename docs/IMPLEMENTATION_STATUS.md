# Active revision status (2026-09-23)

The M0–M6 delivery below is a preserved release milestone. Current development is
on `feat/code-elimination-v2`: v5 method91845ac passed the three development gates
but FAILED the completed fixed held-out validation (60 cells, protocol1ea7f02).
Input passes, coverage and actual-source-elimination fail; adaptive deleteszero
originalstatementheads in heldout sentviews. Continue development; do not seal.
See [heldout decision](module-elimination-heldout-v5-decision.md),
[module-elimination-v5-decision.md](module-elimination-v5-decision.md) and the
[actual code-elimination example](code-elimination-v5-worked-example.md).

Final tooling freeze4b67097 passes353tests/3artifact-only skips, Ruff and mypy,
including actual canonical and nativeCoverUp sandbox integration. The shared
Thonny compatibility issue was corrected in two preserved Conda clones; final
56execution checks and96initialpayload checks all pass. The480-cell protocol
remains an unsealed candidate pending further method development; no formal
generation has started. Preparatory correctness checks do not establish efficacy.

V6 development implementation now passes387tests/no skips, Ruff and mypy46srcfiles,
including canonical/native integration. Common verified test-subset admission and
genuine-deletion-only criterion/AST reconstruction are documented in
[module-elimination-v6-protocol.md](module-elimination-v6-protocol.md). Its120run
six-module development matrix is now running from frozen8f8f0a4 after final
6canonicalcell/24payload preflight. All120results will be analyzed together.
Fresh three-project validation60 is prepared and guarded, not launched.
V5 failedheldout evidence is retained.

---

# Verified delivery: M0–M6

Completed 2026-09-23. Runtime freeze `a506148` passed **159 tests**, Ruff and mypy
in the independently reconstructed `adaptive-testgen-final` Conda environment.
The preceding clean installation at `347ae9d` passed157 tests; two added regression
cases and their fixes passed the full159-test suite at the final runtime freeze.
Hosted GitHub Actions has not been independently observed; these are local checks
using the checked-in CI/check commands, including actual Bubblewrap and native
CoverUp integration with its independently rebuilt environment.

| Gate | Acceptance evidence |
|---|---|
| M0 | Independent Git/package, Conda definitions/exact locks, clean reconstruction, schemas, third-party provenance, offline CI workflow |
| M1 | Original-source read-only execution, SlipCover coordinates/denominators, failure classification, stable-suite acceptance/final replay, independent pure aggregation |
| M2 | Full/CFG/dependency strategies, original-coordinate rendering, static summaries and retrieval, gain-triggered reconstruction/reset, module budget/callable selection; replay regressions |
| M3 | Bounded async work, rate/retry limits, durable shared/global/per-run budgets, atomic locked checkpoints, source/code/env resume checks, crash/cancel/429/unknown-spend tests |
| M4 | 4 mechanism cells; 3 dependency modes; real pinned LLMLingua2; historical CoverUp native algorithm with disclosed transport/sandbox adapter; Pynguin; same-state history forks with actual11223/11223 input-token calibration |
| M5 | 72 primary +16 extension real tasks, all preserved and uniformly remeasured; source-to-run-to-report provenance; cost-prefix/endpoint figures, failure/rejection/NA policies, repeat uncertainty and recommendations |
| M6 | 24 independently reconstructed CM/PY environments;509/509 import/universe matches; immutable manifests/strata;12216-cell proposed multi-budget/repeat matrix; reporting and operations handoff |

## Results and limits

Primary72:53 targets_complete,9 stagnation,10 prompt_rejected. All have verified
final partial-or-complete suite metrics; empty accepted suites correctly report
zero covered targets. The original62 completed results exactly match independent
remeasurement. Extensions16:10 complete,3 stagnation,1 tool_limit,1 rejected,
1 round_limit. The full matrix is represented, with original scheduler failures
retained separately. [Internal report](reports/2026-09-23--redevelopment-pilot--r01--round-review.md)
contains numerical results, caveats and budget/repeat recommendations.

No superiority claim follows: only3 selected projects, high context fallback, and
all12 exploratory multiplicity-corrected p-values equal1. Historical pilot wall
time omits initialization; recovered rejection wall proxies are excluded from time
comparisons. Current code fixes initialization accounting and records overruns.
No-usage requests retain reservations; known cost is not a supplier invoice.

CoverUp v2 accepted8 files before its24-call limit; shared replay passed with
90.48% line/100% branch coverage on one module. This is the historical native
algorithm adapted to Luna and isolation, not exact historical model/environment
replication. Pynguin's3 real module trials preserve skip/xfail failures rather than
claiming their coverage. Compression and history evidence are engineering checks.

## Formal experiment boundary

The draft covers509 modules ×4 variants ×3 independent repeats ×$0.01/$0.03:
12216 runs and$244.32 summed ceilings. It is deliberately **not launched** and
cannot pass the live CLI draft guard. Current authorization is$200 cumulative for
implementation/pilot; neither the ledger ceiling nor experimental scope was
silently expanded. M6 readiness does not mean formal results or manuscript
revision are complete. Original code, Overleaf and historical results are intact.

## Reproducibility entry points

- [README](../README.md): setup and executable examples.
- [Operations](operations.md): canonical campaign, resume, reporting and timing.
- [Formal protocol](formal-protocol.md): module identity, strata, planned matrix.
- [Acceptance review](acceptance-review.md): findings and closure evidence.
- [Release inventory](release-evidence.json): freezes, logs, reports, locks and hashes.
- `artifacts/reports/primary-v2/`, `artifacts/reports/extensions-v2/`,
  `artifacts/history-pilot-v1/report/`: complete analysis outputs.

Large artifacts are preserved locally under ignored `artifacts/`; Git contains
code, locks, protocols, reports and their checksum inventory. Restore these
artifacts at the recorded paths to resume historical runs; do not rewrite their
fingerprints to bypass compatibility checks.
