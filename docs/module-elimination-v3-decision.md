# V3 development gate: independent accounting decision

**The primary lower-input gate fails.** Across all 60 completed tasks (three modules, four arms, five repeats), adaptive/full module-macro input ratio is **1.027395 using observed usage**. Unknown requests remain reserved, not zero. Allowing their input usage anywhere within the exact request reservation bounds gives **[1.016340, 1.045634]**. Even its favorable endpoint exceeds 1. Coverage remains within the declared tolerance, and local post-gain source reduction exceeds 10%; those results do not override the failed primary input gate.

This is development evidence from frozen `4bc4196`, not a held-out confirmation or a formal significance/noninferiority test. Under the stated development gate, these results do not justify advancing v3 as an efficiency-passing method. Preserve the already selected held-out modules and freeze any subsequent design independently rather than replacing modules based on these outcomes.

## Independent accounting

Evidence: `artifacts/reports/module-elimination-dev-v3/gate-audit.json`. It records all 60 original run IDs and result hashes, module/repeat totals, six unknown request audit hashes, exact reservation identities and formulas. Inputs come directly from the preserved ledger snapshot and each original result, not successful-only aggregates. Every module/arm has exactly repeats 0–4.

The primary quantity is the arithmetic mean across modules of `mean_repeat(input_adaptive) / mean_repeat(input_full)`. With five repeats per cell, each module ratio equals the ratio of its five-run sums. Cached input is already included in provider input tokens and is not added a second time.

| Module | Full known input total / mean per run | Adaptive known input total / mean per run | Known ratio | Admissible ratio interval | Requests full / adaptive |
|---|---:|---:|---:|---:|---:|
| codetiming | 16,206 / 3,241.2 | 16,401 / 3,280.2 | 1.012033 | [1.012033, 1.012033] | 10 / 10 |
| flutils | 92,619 / 18,523.8 | 99,894 / 19,978.8 | 1.078548 | [1.078548, 1.078548] | 19 / 21 |
| validation | 80,654 / 16,130.8 | 79,977 / 15,995.4 | 0.991606 | [0.958440, 1.046321] | 35 / 28 |
| Module macro | — | — | **1.027395** | **[1.016340, 1.045634]** | 64 / 59 total |

Per-repeat observed input vectors, in repeat order 0–4:

- codetiming full `[3322, 3166, 3143, 3157, 3418]`; adaptive `[3286, 3296, 3156, 3328, 3335]`.
- flutils full `[24361, 18315, 19387, 18205, 12351]`; adaptive `[11941, 24523, 18236, 27205, 17989]`.
- validation full `[9334, 10788, 16349, 19859, 24324]`; adaptive `[19955, 16689, 19445, 7162, 16726]`. Full repeat 2 and adaptive repeat 3 have additional unknown usage; these vectors are not complete usage estimates.

Pooled observed inputs are 189,479 full versus 196,272 adaptive (+3.585%). That pooled ratio is a secondary weighting, not the primary 2.740% module-macro increase. Adaptive made five fewer requests overall, yet its observed input volume increased.

## Unknown usage and bounds

All six unknown records are preserved HTTP 400 provider responses without usage. They are not assigned zero cost or input. For each exact audit payload, the frozen model adapter reserves:

`input_bound = len(json.dumps(payload, ensure_ascii=False).encode()) + 512`

The audit verifies `input_bound + payload.max_output_tokens == ledger.reserved_tokens`; all six output reservations are 2,048 tokens. These are engineering admissible bounds under the ledger's text-token reservation assumption, not provider-confirmed usage or statistical confidence intervals.

| Arm | Unknown requests | Sum input bounds | Sum total-token reservations |
|---|---:|---:|---:|
| Full | 1 | 2,791 | 4,839 |
| Adaptive | 1 | 4,413 | 6,461 |
| CFG | 1 | 2,791 | 4,839 |
| Legacy backward | 3 | 11,004 | 17,148 |

The lower ratio endpoint assigns adaptive unknown input zero and full unknown input its maximum; the upper endpoint reverses these assignments. Even replacing input bounds with the broader **entire token reservations** yields module-macro interval **[1.008687, 1.054098]**, still wholly above 1. Thus missing usage cannot rescue the input gate within either stated reservation envelope. Validation's own interval crosses 1 and does not establish a module-specific saving.

Actual settled dollar cost is a separate outcome: full $0.028545010 plus $0.001372875 unknown reservation; adaptive $0.027241930 plus $0.001575625 reservation. Those cost intervals overlap. The primary input-token failure must not be rewritten as a settled dollar-cost conclusion; caching and output composition affect prices.

## Coverage and local mechanism gates

Final canonical module-macro line coverage is 99.87097% full versus 99.69892% adaptive, a **−0.17204 percentage-point** difference. Branch coverage is 99.89583% versus 99.37500%, a **−0.52083 point** difference. Both satisfy the declared −5 point engineering tolerance. Codetiming and flutils are complete in both arms; validation mean line coverage is 99.61290% full versus 99.09677% adaptive, and branch coverage 99.68750% versus 98.12500%. This is a tolerance check, not statistical proof of equivalent coverage.

The existing exact sent-context analysis reports the following post-gain source reductions relative to same-state full reconstructions:

| State population | Context-occurrence weighting | Unique-state weighting | Active-request weighting |
|---|---:|---:|---:|
| Adaptive's own sent states | 12.5645% | 11.0858% | 13.6579% |
| All-arm pooled sent states | 14.5992% | 12.5217% | 15.1590% |

Each has two eligible modules; codetiming has no incomplete post-gain sent context and is NA, not silently dropped from the three-module inventory. These local source measures exceed the 10% conditional source target under every displayed weighting. For all-arm states, complete serialized-request source-only substitution reduces local tokens by 5.1570% post-gain and 1.2367% across all requests. These reconstructed prompt deltas do not establish actual API savings.

The controlled legacy arm has 212,656 observed input tokens, 66 requests and three unknown usage records; CFG has 209,576 and 70 requests with one unknown. Keep those arms and their failures in the development record. No source-gate result establishes superiority over all historical elimination methods.

Decision: retain v3 as evidence that bounded source deletion can reduce selected post-gain views while failing the current end-to-end input-efficiency criterion. A separately disclosed warm-start mechanism experiment may study incremental generation, but cannot replace this cold-start result or retroactively turn its gate into a pass.
