# Common auxiliary-context changes in v3

On the 205 recorded v2 request payloads, compact target coordinates and verified
AST-docstring filtering together reduce **local complete-request tokens by
29.44% under equal module weighting**. Most savings come from the initial,
large coordinate lists. These are common harness improvements applied to every
arm; **none of this reduction is attributed to source-code elimination**.

This is a paired offline substitution, not a live v3 outcome, billed-token
measurement, or prediction of future request counts. It makes zero API calls.

## Evidence and exact controls

Artifacts are in `artifacts/auxiliary-context-v3/`: `measure.py`, `analysis.json`,
`requests.csv` and `summary.csv`. The script runs with the frozen v3 provider and
target encoder at commit `4bc4196`:

```bash
PYTHONPATH="$PWD/artifacts/worktrees/elimination-dev-v3/src" \
  conda run --no-capture-output -n adaptive-testgen python \
  artifacts/auxiliary-context-v3/measure.py
```

Existing output files are preserved: this command refuses to overwrite its
recorded JSON/CSV outputs. The artifact includes evaluated implementation paths
and SHA256 hashes, original target/dependency file hashes, request hashes and the
historical exact-match audit hash.

All **205/205 requests and 112 distinct sent context instances** match; there are
no gaps. These include 203 requests with completed usage and two with unknown
status: recorded payload analysis does not establish their billed usage. All 36
runs use prefetch and `shared_full` support. The dependency provider reads the
**complete original active target**—either the module or the selected callable—
using its observed configuration and original source hash; it never reads a
reduced source view.

For each request, only the exactly matched active user message is changed. The
source view, support, system text, earlier messages, tool schema and all other
request fields remain identical. There are four substitutions:

1. Unchanged payload, which reproduces its exact original user-message text.
2. Compact target coordinates only: one file path, line integers and branch
   pairs. Every line/branch/exit coordinate roundtrips to the same `Target` set.
3. Dependency docstring constants only: regenerated records must have identical
   lookup population, missing entries and every non-constant field. An independent
   AST parse verifies that only actual docstring nodes are excluded; identical
   string values used as behavioral constants remain eligible.
4. Both auxiliary changes, with source and support still fixed.

The compact representation changes all 205 active messages. Docstring filtering
changes 104 requests, all from validation. Across the 112 matched contexts, 133
dependency-record instances lose 145 docstring-literal entries. These counts are
occurrences, not unique semantic dependencies or independent experimental units.

## Complete serialized-request reductions

Token counts use local `o200k_base`, including JSON escaping and all saved request
fields. Ratios first sum substituted and original tokens within each module, then
average over eligible modules. The pooled column instead sums across all requests;
both weightings are retained.

| Historical phase | Substitution | Module-macro reduction | Pooled-request reduction |
|---|---|---:|---:|
| All states | Compact coordinates only | 27.131% | 24.455% |
| All states | Dependency docstrings only | 2.310% | 3.043% |
| All states | Both | **29.441%** | **27.498%** |
| Initial | Compact coordinates only | 34.562% | 34.777% |
| Initial | Dependency docstrings only | 2.124% | 2.660% |
| Initial | Both | **36.686%** | **37.438%** |
| After gain | Compact coordinates only | 2.559% | 2.577% |
| After gain | Dependency docstrings only | 3.976% | 3.853% |
| After gain | Both | **6.536%** | **6.430%** |

All-state and initial macros include three modules. After-gain macros include
only flutils and validation; codetiming has no sent post-gain opportunity and is
explicitly NA. The unchanged baseline contains 877,327 local serialized tokens;
the combined substitution contains 636,084. Those figures are not provider input
usage and do not imply the same percentage decrease in API cost.

The per-module all-state reduction is 34.437% for codetiming, 26.165% for flutils,
and 27.722% for validation. Docstring filtering contributes zero on the observed
codetiming/flutils dependencies and 6.931% on validation. This distribution makes
the weighting choice visible instead of selecting a favorable aggregate.

## Attribution and limitations

The new branch-pair explanatory sentence in v3 system instructions is deliberately
not included, because system text is held constant. Changes in output budgets,
source selection, output-definition restoration, follow-up dialogue or generated
tests are also outside this counterfactual. Earlier historical messages are not
retroactively compacted; only the active prompt changes.

These results therefore isolate input-side representation overhead. The large
initial-coordinate saving can improve every strategy, including full source.
It cannot support a claim that adaptive elimination produced a 29% reduction.
Likewise, the earlier 3.59% post-gain source-only complete-request reduction and
these auxiliary percentages have different baselines; do not add their aggregate
percentages to manufacture a combined gain. A composed comparison or actual v3
request accounting must measure the combined configuration directly.
