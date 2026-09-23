# Code-elimination development pilot v2

Status: protocol and offline analysis workflow prepared; final live evidence is
pending. This document does not imply that the 36 planned runs have completed.
The frozen runtime is `5fb88af`, using a separate `elimination-dev-v2` worktree.

The proposed 36-run matrix compares full, CFG, legacy backward and adaptive on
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
  --results artifacts/module-elimination-dev-v2 \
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

Live result tables and conclusions will be added after the root agent confirms
terminal task evidence and the analysis script completes successfully.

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
