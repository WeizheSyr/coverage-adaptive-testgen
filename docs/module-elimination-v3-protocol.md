# Development pilot v3

Declared before v3 paid generation. Preserve the complete v2 negative result:
adaptive sent more total input tokens despite smaller matched source views. This
iteration repairs omitted output dependencies and a compiler-dependent coverage
denominator. It is further development on the same three modules, not confirmation.

## Fixed design

`configs/module-elimination-dev-v3.json`: codetiming/_timers.py,
string_utils/validation.py and flutils/packages.py; full, cfg, legacy_backward and
adaptive; five independent repeats per cell, 60 runs. Five repeats reduce reliance
on the three-run development sample; they do not establish generalization.
Each run retains 20 rounds, 5 stagnant rounds, 28 requests, 250000 tokens,
USD0.25 and 1800 seconds. Summed run ceilings USD15; the unchanged canonical
USD200 campaign controls cumulative spending. Same model and sampling as v2.

All arms use canonical original-source coverage, shared_full support, the same
full-target dependency provider, selector, session reset and immutable SUT execution.
All arms receive compact target coordinates and dependency summaries excluding AST
docstring constants. Those common changes are auxiliary compression, not source
elimination. Cross-version totals cannot isolate the effect of any one change.

Adaptive v3 retains bounded output dependencies, including necessary definitions
and local mutations; it selects a reduced source only when its o200k_base token
count is strictly lower than the full source. This is a local source selection
rule, not a guarantee about model billing, additional requests or final coverage.
Unselected proposals and unsent contexts cannot count as realized elimination.

## Analysis fixed before generation

Report every planned cell, stop and failure. Final line and branch coverage use
the same canonical source universe for initial, candidate, admission and final
whole-suite execution. Unknown API usage remains conservatively reserved.

Report actual provider input/output/cache tokens, requests and known plus reserved
costs. Primary engineering efficiency comparison is the module-macro ratio of
mean total input tokens, adaptive/full, with all five repeats included. Also show
pooled input/output tokens and module-specific results. Missing usage is explicit;
do not silently treat it as zero or claim a complete billing comparison.

For source elimination, report original statement deletion, actual sent source
tokens and matched full-source counterfactuals. The source reduction target is
at least 10% module-macro reduction among modules with incomplete post-gain sent
contexts; show pooled-request and unique-state weighting alongside it. Modules
without such opportunities are NA with counts. The complete serialized-request
counterfactual preserves system, history, tools and auxiliary text and changes only
the active source. Local counterfactual savings are distinct from actual billing.

Live engineering usefulness requires lower module-macro total input usage than
full and final line and branch coverage each within 5 percentage points of full
in module-macro means. Report uncertainty and per-module tradeoffs; this tolerance
is not a formal noninferiority test. Also compare controlled legacy_backward under
identical settings, including failure/repair rates and deleted statement counts.
Do not equate historical paper values with acceptance targets.

## Next gate

Freeze method and evaluator only after development analysis. Preserve the already
selected three held-out modules (ansible.utils.jsonrpc, blib2to3.pgen2.parse,
pysnooper.utils); do not replace them based on generated outcomes. Their v3 matrix
and evaluation thresholds must be frozen before generation. If development fails,
retain results, diagnose and explicitly version the next change. The formal
protocol must fit the remaining canonical budget and disclose development versus
held-out evidence; the old 12216-run draft remains unlaunched.

## Analysis clarification during development execution

After launch (8/60 terminal records observed, before aggregate usage analysis),
clarify the source gate's state population: report adaptive's own actually sent
post-gain states against full reconstructions at those exact states, alongside the
all-arm pooled-state comparison used in earlier offline diagnosis. Neither may
replace the other after results are seen. Gate conclusions must identify the
population and weighting; a pass only on a favorable population is insufficient
for a general live-source-reduction claim. This clarification is developmental,
not a claim that this additional detail was preregistered before launch.

The planned held-out v3 matrix has60runs with the same preselected modules and
five repeats. It remains `dry_run_only` until the development decision and method
lock. Its generation has not started.
