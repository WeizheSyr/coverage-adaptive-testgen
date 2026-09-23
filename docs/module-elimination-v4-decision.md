# V4 development decision

**V4 fails the predeclared primary lower-input gate.** The module-macro adaptive/full ratio of five-repeat mean input usage is **1.026557** on known usage, with admissible unknown-usage bounds **[1.012663, 1.026557]**. Coverage passes its tolerance and genuine post-gain source deletion is present. Those results do not override the primary failure. Pooled input savings and the secondary legacy comparison must remain separately labelled.

All 60 runs are terminal in `artifacts/module-elimination-dev-v4`; the frozen generator is `20bbfb6`. Evidence is `artifacts/reports/module-elimination-dev-v4/{analysis.json,gate-audit.json,ledger-snapshot.json}` and the exact request audits. This review independently rejoined original results to ledger requests, verified all five repeats per module/arm for the primary comparison, recomputed the module ratios and exact byte-plus-512 reservation for unknown full usage, and reproduced the primary known/lower values exactly. No new execution or API calls were made.

## Primary input and coverage gates

| Module | Full known input, five runs | Adaptive input, five runs | Adaptive/full known ratio | Requests full/adaptive |
|---|---:|---:|---:|---:|
| codetiming | 16,283 | 19,430 | 1.193269 | 10 / 11 |
| flutils | 99,048 | 79,076 | 0.798360 | 21 / 16 |
| validation | 71,422 | 77,710 | 1.088040 | 21 / 32 |
| Module macro | — | — | **1.026557** | 52 / 59 total |

Adaptive has no unknown usage. Full has one unknown request with an input bound of 2,845 tokens, verified from the exact serialized payload and its 4,893-token total reservation (2,048 output). Assigning all that unknown input to full produces the favorable macro endpoint 1.012663, still above 1. The interval is an engineering reservation envelope, not a confidence interval. No missing usage is assumed free.

Pooled input is **176,216 adaptive versus 186,753 known full**, a 5.6422% reduction; its admissible ratio is [0.929419, 0.943578]. This differs from the primary macro result because modules have different input volumes. The favorable pooled result does not justify changing the primary weighting after observation. Adaptive made 59 requests versus full's 52.

Final canonical module-macro line and branch coverage are both 100% for adaptive. Full is 99.74430% line and 99.79482% branch, giving adaptive differences of **+0.25570 and +0.20518 percentage points**. Both pass the declared −5-point tolerance. This is a developmental engineering tolerance, not a statistical noninferiority claim.

Adaptive settled cost is USD0.026092950. Full settled cost is USD0.023975135 plus USD0.001379625 reserved for unknown usage; even full's known-plus-reservation total USD0.025354760 remains below adaptive's settled cost under this accounting envelope. Lower pooled input therefore does not establish lower cost: output/cache composition and additional requests matter.

## Genuine deletion and the source gate

The exact sent-state comparison contains **36 adaptive contexts associated with 59 requests**. Fourteen contexts use text smaller than their same-state full reference; 22 retain full source. On adaptive's own 21 post-gain contexts, 14 reduce source. Original statement-head accounting records **126 deletions out of 388 original statement occurrences** across those post-gain contexts, or **170/538** when weighted by their 31 active requests. These are occurrence-weighted original AST statement heads, not independent program statements or test observations; synthetic passes are excluded. They establish actual source deletion in the selected views rather than merely formatting compression.

The predeclared conditional source-token target is also met on adaptive's own actually sent post-gain states:

| Weighting | Module-macro source-token reduction |
|---|---:|
| Context occurrence | 19.0617% |
| Unique source state | 17.5570% |
| Active request | 19.3625% |

Two modules are eligible; codetiming has no incomplete post-gain sent context and remains an explicit no-opportunity module. Do not describe this conditional result as a three-module average reduction. Across all-arm matched states, source-only substitution into complete serialized requests gives a 5.7008% post-gain module-macro local-token reduction and 1.1889% across all requests. Those counterfactual local estimates are not provider billing or observed end-to-end savings.

## Controlled legacy and other arms

The separately named adaptive/legacy-backward module-macro input ratio is **0.988711**, with admissible bounds **[0.925481, 0.988711]**. Adaptive uses less macro input than this controlled legacy arm within the recorded reservation bounds. Per-module known ratios are 1.182881 codetiming, 0.851488 flutils and 0.931763 validation; the result is not uniformly favorable across modules. This is the disclosed controlled legacy implementation, not a statement about every historical elimination method.

Legacy has 192,695 known input tokens, 60 requests and four unknown requests; its line/branch macro coverage is 99.41437%/98.96780%. CFG has 264,840 known input tokens, 78 requests and one unknown; coverage is 92.53501%/92.30429%. Preserve every refusal, repair and completed result rather than reporting only successful cells. Comparisons with legacy or CFG do not replace the fixed full-source primary baseline.

Decision: the source mechanism works on some partially covered contexts, and the controlled legacy secondary comparison is favorable, but v4 has not met its cold-start engineering efficiency criterion. Keep this as development evidence. Do not claim a passed method lock or confirmation-ready efficiency result on this basis; any subsequent experiment or changed acceptance criterion requires an explicitly prospective protocol, with this failed primary result retained.
