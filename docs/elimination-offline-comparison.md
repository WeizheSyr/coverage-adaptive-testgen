# Same-state code-elimination comparison

This offline comparison applies `full`, `cfg`, `legacy_backward`, and `adaptive`
to the **same original source, selected callable, and remaining coverage targets**
for every uniquely linked historical sent context. It performs no API calls and
does not measure generated-test quality or claim semantic equivalence.

```bash
conda run -n adaptive-testgen python scripts/compare-elimination.py \
  --audit artifacts/context-audit-v2-final/audit.json \
  --output artifacts/elimination-offline-new
```

The output directory must not exist. `comparison.json` preserves every context ×
strategy measurement, metadata and original coordinates; `rows.csv` and
`summary.csv` expose the same observations. Input checkpoint hashes and original
source hashes are verified. Updated script versions snapshot implementation
hashes and reject a code change during comparison; source implementations must
settle before an artifact is treated as a reproducible comparison freeze.

## Units and controls

The historical audit proves exact complete-message equality, linking 108 sent
context instances from 88 runs. These correspond to only **18 unique original-
source/qualname/remaining-target states**. All 63 constructed-but-unsent contexts
are excluded. Four strategy views per sent instance produce 432 comparison rows.
These are repeated observations, not 432 independent experimental units.

Results distinguish context-instance weighting, unique source-state weighting,
active-request weighting (220), and all historical prompt occurrences including
retained history (233). Deduplicated source-state summaries omit common-prompt
means because support and dependency content can differ between historical runs.
No significance test or pseudo-independent confidence interval is computed.

The source-only comparison holds target coordinates fixed. Common-prompt tokens
hold **historical support and dependency strings byte-for-byte constant**, and
replace only the source view. Native/optimized-support token totals are reported
separately. “Common prompt” means the complete target user-message text; it does
not include system instructions, earlier history, tool schema or model output.
It uses local `o200k_base` estimates, not billed API usage.

## Code-deletion and target-retention definitions

Original AST statement counts include the selected callable wrapper and all
original `ast.stmt` descendants. Retained statement heads use original source
coordinates. Each compound statement and its descendants count separately; a
surviving head does not imply its entire body survives. Same-line ambiguity is
reported explicitly. Statement count reduction is distinct from LOC reduction
and token changes caused by formatting or coordinate markers.

Legacy `ast.unparse` output is measured using its `statement_origins` evidence,
not new rendered line numbers. Synthetic passes do not count as retained original
statements. Merged/inverted guard rewrites can preserve an original criterion
without retaining its verbatim line or a separate AST statement. Therefore
criterion retention (resolved original statement or preserved predicate/seed)
is reported separately from original-line retention. Negative exit destinations
are not treated as missing source lines. Full metadata remains available for
manual inspection of opaque regions, rewrites and output-closure additions.

Each row includes module, run, context index, creation round and phase
(`initial`/`after_gain`), fallback reason, statement/LOC/token counts, target
mapping, and shared/native support measurements. `predecessor_statement_count`
and `output_added_statement_count` distinguish the predecessor core from output-
related context additions for adaptive views.

## Provisional v1 observation

`artifacts/elimination-offline-v1/` is preserved as a developmental snapshot while
the new methods were still being reviewed. It predates the implementation-hash
freeze check and final rewritten-predicate retention refinement. Do not use it as
a final method-performance claim.

In that snapshot, across 108 context instances (2,319 original statement heads),
CFG removed 298, legacy backward removed 385, and adaptive removed only 10.
Adaptive's average source token ratio was 1.119 against full: coordinate/fragment
rendering increased prompt length despite minor deletion. On four distinct
post-gain `bump_version` states, adaptive retained all 39 statement heads, with
source token ratio about 1.26. Most initial-state fallbacks were expected header
or module reference views; the post-gain closure behavior is the actionable issue.

These findings were sent to method implementers before any new pilot. A final
rerun must use settled code in a new artifact directory and record whether the
actual deletion—not merely formatting—improves. Generated-test validity and
coverage still require the separately authorized bounded pilot.

Four focused tests cover rewritten AST origin counts, constant support/dependency
controls, exit destinations, and retained rewritten predicates. Conda tests,
scoped Ruff and mypy pass.

## Authoritative settled comparison: v4

`artifacts/elimination-offline-v4/` includes the final legacy opaque/target
fallback handling, adaptive output-evidence and else-separator fixes, and the
explicit separation of original coordinate representation from verbatim line
mapping. All recorded implementation hashes match the settled files. V1–v3 remain
preserved development evidence; use v4 for the following numbers.

Across the 108 sent context instances, with 2,319 original statement heads:

| Strategy | Deleted statement heads | Fallback contexts | Mean source-token ratio | Mean common-prompt ratio |
|---|---:|---:|---:|---:|
| Full | 0 | 0 | 1.0000 | 1.0000 |
| CFG | 298 | 91 | 0.9561 | 0.9833 |
| Legacy backward | 364 | 91 | 0.9384 | 0.9765 |
| Adaptive | 342 | 4 | 1.0043 | 0.9912 |

Only 20 of these context instances occur after coverage gain. Their 585 original
statement heads yield 298 deletions for CFG (50.9%), 364 for legacy (62.2%), and
342 for adaptive (58.5%). All four strategies retain every requested criterion
under the explicitly separated original-coordinate/rewritten-predicate rules.
On four distinct post-gain `bump_version` states, adaptive deletes 27, 22, 20 and
16 of 39 heads; the output-evidence addition is one statement-region root each.
This confirms that the earlier broad output closure no longer restores the
entire function.

Fewer fallbacks do not establish a token advantage. Adaptive's mean source-view
ratio remains 1.0043 across context instances, and its common-prompt ratio is
0.9912; legacy is smaller on these historical states. Request weighting changes
the mix: adaptive source/common ratios are 0.9875/0.9855 over 220 active requests.
These are distinct descriptive weightings, not interchangeable performance
claims. The new live pilot must determine whether retained output evidence aids
validity or coverage sufficiently to justify its extra context.
