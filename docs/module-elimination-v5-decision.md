# V5 development decision

**V5 passes the predeclared development input, source and coverage gates. Lock
method runtime `91845ac215a7386b149fd6eae1f3b4e221281620` for the already selected
held-out confirmation.** The primary adaptive/full module-macro input ratio is
0.857538; its conservative unknown-usage envelope is **[0.857538, 0.867098]**.
This supports proceeding to confirmation, not a formal generalization claim.
Keep the failed V2–V4 development decisions and the prospective held-out sample.

## Evidence and independent checks

Inputs are `artifacts/module-elimination-dev-v5` and
`artifacts/reports/module-elimination-dev-v5/{analysis.json,gate-audit.json,ledger-snapshot.json}`,
plus `sent-contexts/audit.json` and `same-state-comparison/comparison.json`.
The independent review verified all 60 expected IDs by expanding the prospective
config through RunConfig defaults, all 60 valid final original-source results,
identical initial/final universes, generator commit 91845ac, all 63 gate provenance
file hashes, the frozen comparison implementation hashes, and 227 exact request
joins to their original audits and the fixed ledger snapshot. There are five
repeats per module/arm, no missing cells, and no successful-only filtering.
The comparison's context implementation is the frozen v5 worktree, not the
subsequently extended main runtime. The recorded comparison script hash is also
verified; it is a separate analysis component.

All four unknown-request audit hashes and input bounds were independently checked
against `len(json.dumps(payload, ensure_ascii=False).encode()) + 512` and total
reservation minus 2,048 output tokens. No unknown usage is charged as zero.
The bounds below are reservation envelopes, not statistical confidence intervals.

## Primary input and final coverage

| Module | Full known input | Adaptive known input | Adaptive/full | Requests full/adaptive |
|---|---:|---:|---:|---:|
| codetiming | 17,232 | 17,623 | 1.022690 | 10 / 10 |
| flutils | 137,825 | 84,988 | 0.616637 | 27 / 14 |
| validation | 97,313 | 90,821 | 0.933287 | 28 / 22 |
| Total requests | — | — | — | 65 / 46 |

The primary estimand averages the three ratios of five-repeat mean inputs;
independent recomputation reproduces 0.857538 exactly. Full has no unknown usage;
adaptive has one validation request bounded by 2,791 input tokens. Assigning its
entire bound to adaptive gives 0.867098, still below one. Thus the observed
module-macro reduction is 14.2462% on known usage and at least 13.2902% within the
reservation envelope. Codetiming itself is slightly worse; the result is not
uniformly favorable across modules.

Pooled input is 193,432 adaptive versus 252,370 full, ratio [0.766462, 0.777521].
This separately weighted result does not replace the macro primary estimand.
Adaptive settled cost is USD0.022483200 plus USD0.001372875 unknown reservation;
full settled cost is USD0.028643095. Cost and input reductions are distinct
observations; input includes cached input once, without adding cache counts again.

Final module-macro coverage is 99.827957% line / 99.791667% branch for adaptive,
versus 99.878049% / 99.898990% for full. Differences are **−0.050092 and −0.107323
percentage points**, passing the declared −5-point engineering tolerance. These
are descriptive development comparisons, not statistical noninferiority tests.

## Actual statement elimination and conditional source gate

Adaptive actually sent **28 contexts associated with 46 requests**. Nine selected
views are shorter than their same-state full source, and **all nine delete
original AST statement heads**; there are **zero format-only shorter views** in
this sample. The remaining 19 contexts retain the complete source view. This
classification was independently checked against the original parsed AST and
selected original line maps; it does not infer deletion from `proposal_used` or
from token length alone. Every adaptive row retains all its reported criteria.

Adaptive's own 13 post-gain contexts account for 20 requests. They remove
**56/234 original statement-head occurrences** (23.9316%), or **92/348** when
weighted by active requests (26.4368%). Across initial and post-gain contexts the
counts are 56/2,014, or 92/3,220 request weighted. These are repeated occurrences
of original statements, not distinct deleted program statements or independent
experimental observations. Source is never deleted from the executable SUT.

Paired source-token ratios were independently recomputed using full and adaptive
views at the same run/context state, first taking a ratio of weighted token sums
inside each eligible module and then averaging modules:

| Weighting | Adaptive/full source ratio | Reduction |
|---|---:|---:|
| Context occurrence | 0.864961 | 13.5039% |
| Unique source state | 0.884653 | 11.5347% |
| Active request | 0.851665 | 14.8335% |

All pass the 10% conditional source target. Only two modules have a sent incomplete
post-gain opportunity; codetiming is explicit no-opportunity, not a zero-savings
observation inserted into this conditional mean. The corresponding common user
prompt reductions are 4.1496% context weighted and 4.5081% request weighted;
fixed support and dependency evidence dilute source-only savings. These local
paired token estimates do not equal observed API input savings, which also
reflect request count, repairs and changed trajectories. Formatting and statement
elimination contributions are not assumed additive.

## Controlled legacy and scope of the decision

Adaptive/legacy-backward macro input ratio is **0.958466**, with independently
reproduced bounds **[0.929052, 0.970129]**. This secondary result is favorable in
aggregate, but module ratios are 1.026443 codetiming, 0.710406 flutils and 1.138550
validation. Even the favorable validation endpoint remains above one. Legacy has
216,571 known input tokens, 61 requests and two unknowns totaling 6,702 bounded
input tokens. Its final macro coverage is 99.913978% line / 99.791667% branch.
CFG has 233,375 known input tokens, 55 requests and one unknown; final coverage
is 99.913978% / 100%. These arms retain every unsuccessful attempt and refusal.

The legacy arm is the disclosed controlled backward-pruning adaptation, not a
reproduction at identical coverage states of the archived 39→13 example. Native
support is not being optimized here: all source-elimination arms share full
support and the same v5 dependency-evidence correctness fix. V5 did not change
the v4 elimination graph or renderer. Its success does not isolate the causal
contribution of the dependency fix from stochastic generation and interaction
with coverage trajectories; it establishes readiness of this complete frozen
method for the predetermined held-out test.

Proceed with that held-out confirmation without changing sample, thresholds,
method, arm budgets or weighting after this result. Formal dispatcher hardening
is separate orchestration work and must preserve the locked generation semantics;
the still-draft 480-run formal matrix is not unlocked by this development result.

Independent audit script and exact successful verification output are preserved
under `artifacts/module-elimination-v5-independent-audit/`. Run the script from
the repository root with the adaptive-testgen Conda interpreter; it makes no API
calls and does not modify input artifacts. Following this decision, root launched
the predetermined held-out campaign with method 91845ac and protocol commit
`1ea7f02`, with source, sample and thresholds unchanged. Held-out outcomes are
not part of this development decision and were not used in this audit.
