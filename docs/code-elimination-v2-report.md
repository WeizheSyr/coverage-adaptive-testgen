# Code-elimination development pilot v2

Status: all 36 development tasks completed. The original denominator mismatch
was repaired through separate canonical remeasurement, with every one of the109
accepted prefixes independently verified. Raw generation artifacts remain intact.
The frozen runtime is `5fb88af`, using a separate `elimination-dev-v2` worktree.

The executed 36-run matrix compares full, CFG, legacy backward and adaptive on
three original modules with three independent repeats. All original module
coverage targets remain in scope. History reset, dependency provider and
`shared_full` support isolate source-code elimination within the shared harness.
Every live request belongs to the existing authorized implementation campaign.

## Reproducible analysis

Once every expected scheduler task is terminal:

```bash
PYTHONPATH="$PWD/artifacts/worktrees/elimination-dev-v2/src" \
conda run -n adaptive-testgen python scripts/analyze-elimination-pilot.py \
  --protocol configs/module-elimination-dev-v2.json \
  --results artifacts/module-elimination-dev-v2-canonical-v3 \
  --generation-results artifacts/module-elimination-dev-v2 \
  --ledger artifacts/api-budget.json --audit-dir artifacts/api-calls \
  --output artifacts/reports/elimination-dev-v2-new
```

The output path must be new. `--allow-incomplete` creates an explicitly partial
report; it does not hide missing tasks. `--skip-comparison` omits only the optional
same-state counterfactual reconstruction. No option issues model requests.

Outputs include `analysis.json`, a ledger snapshot, standard per-run/repeat/paired
metrics under `metrics/`, actual sent-payload evidence under `sent-contexts/`, and
counterfactual same-state views under `same-state-comparison/`. All failures and
missing results remain in the completion record. Costs select exactly the matrix
run IDs, including runs that failed before producing a result. Unknown/pending
reservations stay separate from settled actual spending. API input totals include
cached input once; cache fields are reported separately.

## Questions for the completed evidence

1. How much original code is actually removed in sent contexts, particularly
   after gains? Separate statement heads/LOC from formatting/token changes.
2. What are each strategy's total observed API input/output/cache usage and cost,
   with unknown reservations preserved?
3. What final original-module line/branch coverage and execution validity are
   observed across all independent repeats, including failures?
4. How do matched module/repeat coverage differences against full relate to
   source elimination? Compare the controlled live outcomes with, but do not
   substitute them for, counterfactual reconstructed views.

This is descriptive development evidence on three projects. It supports method
iteration and pilot planning; it does not establish causal or statistically
significant superiority or replace a separately authorized formal benchmark.

Canonical report: `artifacts/reports/module-elimination-dev-v2-canonical-v3`.
Evaluator4bc4196 uses canonical-source-v2, separately recorded from generator5fb88af.
All36 results pass strict reporting after initial/prefix/final replay. Module-macro
line/branch coverage is full100%/100%, adaptive100%/100%, CFG99.785%/99.826%,
legacy_backward99.187%/98.990%. This establishes comparable final coverage for
these development runs; adaptive still used11.46% more known input tokens than
full (62 versus43 requests). The live efficiency objective was not achieved byv2.
Historical candidate trajectories retain their old coordinates; only the separate
remeasured accepted-prefix field is a canonical trajectory.

The reduction analysis reports all context-instance, unique-source-state and
active-request weightings, both across all states and after gains. Per-module
ratios use token sums before division; module macro ratios give each eligible
module equal weight. Modules without a post-gain opportunity remain explicit NA.
No favorable weighting is selected after viewing results.

The complete-request counterfactual additionally substitutes only the active
source component in the **entire saved request JSON**, preserving every other
message, support/dependency string and tool schema. Its local token delta against
a full-source substitute is separate from actual provider token usage and cost.
This is a frozen-state counterfactual, not a prediction of subsequent dialogue.
Exploratory reduction thresholds and their weighting interpretation were clarified
after launch; they are not preregistered formal acceptance statistics.

Use the frozen runtime import path above even if main has subsequent context fixes.
The comparison records hashes of the actually imported context/analysis files,
not a hardcoded main source directory; this preserves same-generator evidence.


## Completed live request evidence

All 36 expected tasks and result files exist. The canonical ledger records 205
requests, with 203 completed usage records and two unknown requests. Settled
spending is $0.08405514; unresolved reservations total $0.003631625. Known input
and output usage is 788,123 and 110,337 tokens respectively.

| Strategy | Requests | Known input | Known output | Settled USD | Unknown reservation USD |
|---|---:|---:|---:|---:|---:|
| Full | 43 | 173,709 | 24,255 | 0.020675345 | 0 |
| CFG | 53 | 218,077 | 31,043 | 0.022557550 | 0.001377375 |
| Legacy backward | 47 | 202,713 | 28,193 | 0.020049725 | 0.002254250 |
| Adaptive | 62 | 193,624 | 26,846 | 0.020772520 | 0 |

Adaptive uses 11.46% more actual input tokens than full in this development set.
Its 62 versus 43 requests split into codetiming 6/6, flutils 19/9, and validation
37/28. Every recorded attempt index is zero; the excess is not transport retry.
Both adaptive and full have two format-repair calls. All use prefetch, with no
tool-request explanation for the difference. Flutils accepted eight candidates
out of 19 for adaptive versus five of nine for full; validation accepted 22/37
versus 18/28. More failed/non-gaining attempts and incremental accepted steps
explain the extra request count descriptively; they do not establish causality.

## Same-state reduction on the new sent contexts

`artifacts/reports/module-elimination-dev-v2-context-only/` contains exact linkage
for all 205 requests, 112 sent contexts and 33 constructed-but-unused contexts.
The independent four-strategy comparison is in
`artifacts/reports/module-elimination-dev-v2-counterfactual/`. Frozen context
implementations are used throughout.

The following post-gain ratios use equal module weight after taking request-
weighted token sums within each module. Only **two of three modules** have sent
post-gain contexts; codetiming is explicitly NA because it has no opportunity.
These are counterfactual reductions on the pooled observed states, not actual
paid-usage differences.

| Strategy | Source ratio | Common user prompt ratio | Complete serialized request ratio |
|---|---:|---:|---:|
| CFG | 0.83885 | 0.94094 | 0.95599 |
| Legacy backward | 0.72090 | 0.90122 | 0.92787 |
| Adaptive | 0.82861 | 0.93701 | 0.94989 |

Adaptive achieves 17.14% source reduction under this exploratory weighting, but
only 5.01% reduction in complete serialized requests. A 10% source threshold and
a 10% complete-request threshold therefore give different outcomes; the latter
is not met. All other weightings remain in the artifacts instead of selecting
only a favorable one. Actual campaign input usage increased, as shown above.

## Coverage invariant blocks the original comparison

The strict generic reporter rejected the original results: all 12 flutils runs
have initial coverage universe size 228 and final size 230, adding original line
coordinates 55 and 132. The other 24 runs do not exhibit that mismatch. The
results had been marked valid by the historical runtime, but that flag does not
override the denominator invariant. No original result is altered or silently
excluded, and no coverage gate is declared passed here. Root is investigating
the coverage probe and preparing separately provenanced evaluation if justified.
