# V3 selected-view efficiency on historical development states

The bounded output-context policy plus no-expansion selection clears the
exploratory **10% post-gain source reduction** threshold on the historical states
under each reported eligible-module weighting. It does **not** clear a 10%
complete-request threshold: the corresponding complete serialized-request
reduction is only **3.59%**. Neither observation predicts a live coverage result,
request count, or billed saving.

Evidence: `artifacts/elimination-offline-v3-selected/`. The comparison covers all
112 historically sent context instances and 205 actual request payloads from the
36-run development pilot, representing 18 distinct source/qualname/remaining-
target states. It preserves exact checkpoint/source hashes and implementation
hashes. `comparison.json` and `rows.csv` contain the four-strategy same-state
views; `module-reduction-weightings.json` reports every weighting;
`complete-request-counterfactual.json` contains 820 request × strategy records;
`complete-request-summary.json` aggregates those records. No API calls were made.

## What was held constant

For every state, the adaptive proposal is compared against the complete original
target at the identical missing-coverage criterion. Only a strictly smaller local
`o200k_base` source view is selected; otherwise the actual selected source is full.
Unused proposal deletions are not counted as selected reductions.

The complete-request counterfactual substitutes only the active source view in
the historical request JSON. It preserves all other messages, historical support,
dependency summaries, tool schema and request fields. Local serialized token
counts are not provider usage. **The common v3 compact-target representation and
dependency-docstring cleanup are not applied here**: their contribution must be
measured separately, so it cannot be credited to source elimination.

## Selection and opportunities

| Module | Sent context instances | Reduced instances selected | Requests using those instances |
|---|---:|---:|---:|
| codetiming `_timers.py` | 12 | 0 | 0 |
| flutils `packages.py` | 26 | 14 | 36 |
| string-utils `validation.py` | 74 | 3 | 5 |
| Total | 112 | 17 | 41 |

Codetiming has no sent post-gain context; its accepted suite completes the
module's historical targets before another generation request. Its post-gain
ratio is therefore **NA**, not a synthetic zero-sized prompt. Flutils contributes
14 post-gain contexts and 36 requests. Validation contributes 62 post-gain
contexts and 102 requests, but 59 of those contexts select full source under the
no-expansion gate. Across all phases, 36 contexts use the module reference fallback
and 59 select full because a reduction would not save source tokens.

## Post-gain module-macro results

First sum selected and full-reference tokens within each module, then divide.
The macro average weights the two eligible modules equally. These are descriptive
counterfactual ratios on the pooled observed states, not independent trials.

| Weight within module | Source reduction | Common user-message reduction |
|---|---:|---:|
| One per sent context instance | 11.765% | 4.318% |
| One per unique source state | 12.972% | NA¹ |
| One per actual active request | **12.392%** | **4.559%** |

¹ Deduplicating source states can collapse different historical dependency/support
strings, so a unique-source-state prompt mean is intentionally not reported.

For actual-request weighting, the per-module ratios show the concentration:

| Module | Post-gain requests | Source ratio | User-message ratio | Complete request ratio |
|---|---:|---:|---:|---:|
| codetiming | 0 | NA | NA | NA |
| flutils | 36 | 0.77207 | 0.91497 | 0.93217 |
| validation | 102 | 0.98009 | 0.99385 | 0.99601 |
| Equal eligible-module mean | — | **0.87608** | **0.95441** | **0.96409** |

The complete-request module-macro reduction is consequently **3.591%**. Pooling
all post-gain requests before division gives 3.820%; this alternative is also
reported, not substituted for the macro result. Most of the benefit comes from
flutils, while validation's short functions often need their whole source once
output definitions and marker overhead are counted.

## All-state ceiling and gate interpretation

Including initial module views lowers the actual-request-weighted module-macro
source reduction to **3.269%**, common user-message reduction to **0.945%**, and
complete-request reduction to **0.870%**. Pooling all complete requests gives
1.271%. Initial module source and unchanged surrounding payload dominate this
ceiling. The source-only gate cannot remove that surrounding cost.

Thus the 10% **post-gain source** gate passes on the two eligible historical
modules; an all-state or complete-request 10% gate does not. If a different policy
counts the no-opportunity module as zero saving rather than NA, the post-gain
three-module source average would be 8.262%, below 10%. Eligibility and weighting
must remain explicit; they were clarified during development, not preregistered
formal statistics.

This audit supports a bounded next-step hypothesis: preserve useful source
reduction in flutils, expose output definitions in short validation methods, and
measure shared auxiliary savings separately. It does not establish that the next
live run will use fewer calls or maintain coverage. The original v2 actual input
usage and its corrected evaluation must remain separate evidence.
