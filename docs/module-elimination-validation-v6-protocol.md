# Prospective V6 three-project validation

This protocol and its60-cell matrix are fixed before inspecting V6 development
outcomes. Execution is conditional on the root's completed V6 method decision;
`dry_run_only: true` blocks accidental launch. This is a technical decision guard,
not a request for further user authorization. No validation API calls are made by
preparation or preflight. If the method changes, do not relabel this preflight as
proof for the changed method.

The fixed source-only selection is
`configs/module-elimination-validation-selection-v6.json`: `pypara.exchange`,
`isort.format`, and `dataclasses_json.core`. The selection excludes all six prior
development projects and the12 formal-sample projects. Its historical88-run
identity audit is linked in the selection artifact. All three selected rows are
CM; this small validation does not establish coverage of the PY suite. Project
and module hash ranks, source features and exclusions are preserved in the
selection; do not replace a selected module because of failures or small gains.

`configs/module-elimination-validation-v6.json` contains three modules × four
strategies (`full`, `cfg`, `legacy_backward`, `adaptive`) × five independent
repeats. No initial generated suite is shared. Module scope, reset history,
prefetch dependencies, shared_full support, original SUT execution and
canonical-source-v2 coverage apply to every arm. Frozen candidate runtime is
8f8f0a414efac0f02f94f7eb85b155af86517de6, including the common structured
passing-test-subset admission and the V6 adaptive source policy. Native CoverUp
is outside this controlled matrix and retains its distinct native algorithm.

Every run has20rounds,5stagnant rounds,28calls,250000tokens,USD0.25 and1800seconds.
Model: gpt-6-luna, reasoning none, initial temperature0, format-repair
sampling0.7/top_p0.95, maximum output2048. Use serial order by
SHA256("validation-v6:"+target_file+":"+repeat), then
SHA256("validation-v6:"+target_file+":"+repeat+":"+strategy).
The new budget label makes all60 IDs distinct from development. The sum of run
ceilings is1680calls,15million tokens andUSD15; these are worst-case caps, not
predicted spend. Only the canonical cumulativeUSD200 ledger may be used.
Preflight takes a read-only snapshot including unknown reservations; it does not
reserve the whole batch or replace runtime enforcement. Recheck headroom at
launch, particularly while development runs are still consuming capacity.

The primary decision rules are unchanged: three-module macro ratio of repeat-mean
complete adaptive/full input must be below1 across all admissible unknown-input
bounds; macro line and branch coverage differences must each be at least
-5percentagepoints; source reduction must reach10% on adaptive's actually sent,
incomplete post-gain contexts, using module-macro ratios of context-instance
source-token sums. Structural no-opportunity modules remain in primary input
and coverage, and in the all-module source sensitivity. Distinguish no opportunity
from an eligible zero reduction. Positive original-statement deletion must be
reported independently of AST formatting/token reduction; never count formatting
alone as elimination. Preserve all failure and unknown cells.

Report the same complete-run cost/input/output/request and coverage metrics,
repeat variability, context-instance/unique-state/active-request source counts,
guard rewrites, complete-payload counterfactuals and raw-candidate versus salvaged
admission outcomes as the V6 development protocol. Controlled legacy is a named
secondary comparator; full remains primary. Do not change weights, thresholds,
seeds or population after seeing results. Three projects provide bounded
validation evidence, not a broad generalization or powered superiority claim.
Formal480 remains separate and unsealed.

The reproducible builder and offline preflight are under
`artifacts/validation-v6-preflight/`. Preflight verifies selected original-source
hashes and import paths, environment fingerprints, six fresh sandbox executions
(empty/import for each module),12 initial Responses payloads and serial order.
Frozen runtime and protocol/config hashes are recorded. Failed preparations remain
visible and cannot be silently excluded or replaced.
