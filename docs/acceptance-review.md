# Targeted M0–M6 acceptance review

Review date: 2026-09-23. Scope: current implementation/reporting/protocol against
`docs/REDEVELOPMENT_PLAN.md`, especially sections 5, 6.2, 6.4 and 8. Runner security
and concurrent CoverUp/history work were deliberately left to their assigned
reviewers. This is a targeted operational review, not an assertion that the
active pilot or every milestone has finished.

## Concrete findings and disposition

| Finding | Why it affects acceptance | Current disposition |
| --- | --- | --- |
| A task that failed before writing result.json disappeared from result-path-only reports. A task absent in every variant escaped even unmatched-pair checks. | Plan §6.4 requires missing/timeout policy with no silent deletion; M6 requires traceable failures. | Fixed in current `evaluation/report.py`: optional `expected_run_ids` and `batch_status_paths` produce explicit `completion.missing_results`, scheduler failures and unexpected IDs. Missing tasks stay separate evidence, never fabricated coverage rows. Root owns CLI flags and pilot complete-matrix reconciliation. |
| A ledger-registered run with no API requests was reported as unknown cost because accounting grouped only request rows. | Small formal budgets can stop before admission; these are evidenced zero-cost runs, not missing accounting. | Fixed: ledger `runs` registrations with zero requests receive zero settled/reserved cost, zero calls and explicit provenance. Missing/unregistered accounting remains NA. |
| Paired project-cluster intervals existed, but no within-task independent-repeat spread was computed. | Plan §6.4 explicitly requires independent generation-run variability. Raw per-run rows alone did not deliver it. | Fixed: `repeat_variability` reports n, mean, sample SD, median, min/max and raw observations/exclusions per fixed task×variant×budget; new CSV export. A single observed repeat has SD=NA, never zero. |
| No general label join or subgroup reporting existed. | M6 and §8 require predeclared complexity subgroups; source-analysis labels alone did not reach results. | Fixed: optional `target_metadata[(project,target_file,qualname)]` string labels produce subgroup summaries/paired intervals and expose unlabelled run IDs. Thresholds are supplied from a predeclared protocol, never inferred from outcomes. |
| Initial universe measurement, first context construction and first compressor execution occurred before the run wall-clock origin. | M5 asks for end-to-end cost; comparing compressor variants with omitted initial work can misstate runtime. | Root-owned fix now visible: `invocation_started`, initialization duration, overrun and explicit timing scope. Root must finish its verification; old frozen pilot timing must retain its historical scope. |
| Formal runs are module-level, while frozen complexity thresholds classify individual methods. The aggregation rule was not explicit. | A module subgroup must be defined before formal outcomes, including modules with no methods. | Fixed in protocol/builder: complex iff any manifested method is complex; ordinary iff methods exist but none complex; no_callable iff none. Frozen extraction includes nested/async methods. Draft v2 includes one target_metadata label record per module. |

## Verification completed for review changes

`conda run -n adaptive-testgen pytest -q tests/test_evaluation.py`: 13 passed.
Scoped Ruff and mypy passed. Regression evidence covers exact sample SD over three
repeats, single-repeat and zero-denominator NA, generic subgroup comparisons,
evidenced zero-request accounting, and failures/missing tasks separated from
observed metric rows. Existing duplicate/fingerprint/pairing/cost tests also pass.
Formal builder/report tests together: 18 passed. The revised full draft v2 again
contains 509 modules and 12,216 configurations. Offline recovered wall-time
proxies retain their numeric evidence and timing provenance but are excluded
from repeat timing statistics and endpoint time plots; settled API costs and
coverage remain usable independently.
No paid model calls, source-SUT edits, or commits were made by this review.

Reporting interfaces added without changing RunConfig or result schema:

```python
build_report(
    result_paths,
    expected_run_ids=[...],
    batch_status_paths=("batch-status.json",),
    target_metadata={
        (project_root, target_file, qualname): {"complexity": "complex", "suite": "CM"}
    },
)
```

Only one current scheduler snapshot per task may be supplied; duplicate task IDs
are rejected rather than choosing a convenient history entry. If no expected
matrix or scheduler status is provided, report completion is explicitly unchecked.
Generic subgroup statistics do not themselves establish that supplied labels were
preregistered, and they do not automatically correct multiple hypothesis tests.

## Remaining completion evidence to collect

1. Finish the active 72-run primary pilot and 16-run extensions, reconcile the
   expected task matrix, produce final-suite coverage/cost/validity tables and
   observed-prefix curves, and explain failures/fallbacks. Derive the requested
   full-budget/repeat recommendation from those actual results. Do not replace
   completed pilot evidence with a source/environment smoke.
2. Finish the separately assigned original-CoverUp and controlled-history gates,
   then rerun integrated checks against the final code. These were not duplicated
   in this review.
3. Verify the root-owned report CLI joins draft target_metadata and exposes
   expected-task reconciliation; the module-stratum rule and label data are ready.
4. Refresh stale status prose after the actual outcome is known: for example,
   `docs/contracts.md` still said no paid generation had occurred at review time,
   while an active frozen pilot was already running. Milestone freezes and memory
   should describe the final verified state, not the earlier startup snapshot.

The actual full benchmark source/environment gate is supported: 24 separately
locked and reconstructed projects, 509 isolated module import probes, matching
original/rebuilt coverage target universes and unchanged source receipts. The
formal matrix is also concretely generated: 12,216 configurations and $244.32
summed proposed ceilings, draft-only and requiring separate authorization. These
facts establish preparation capability; they do not mean the formal experiment
has executed or the method outperforms controls.

## Final root closure

All remaining implementation gates above are closed: runtime a506148 passes159 tests in rebuilt Conda, all72+16 expected tasks are remeasured, nativeCoverUp and3history arms have live evidence, reportCLI reconciles matrix/status/labels, and finalstatus/memory/report are refreshed. See docs/IMPLEMENTATION_STATUS.md and release-evidence.json. Formalbenchmark remainsunrun.
