# Dependency-evidence development v5

Declared after the complete v4 results and before v5 generation. V4 retains its
failed primary macro input gate [1.012663,1.026557], passed coverage tolerance,
and passed conditional source reduction gate. Its favorable pooled input and
legacy comparison do not replace the primary result.

The new hypothesis concerns missing factual dependency evidence. The static
provider did not resolve referenced names introduced by project-local wildcard
imports. Actual validation contexts omitted CREDIT_CARDS despite using that
name; generated tests repeatedly assumed behavior absent from the original
program. This association motivates a general resolver fix, not a causal claim
that every assertion failure was caused by missing dependencies.

V5 adds static, project-confined referenced wildcard bindings and exact assignment
expressions with bounded prerequisite evidence. The implementation must disclose
unsupported dynamic exports, ambiguity and cycles, and never import the project
to discover values. All four source arms use the same corrected provider.
Adaptive statement selection and source rendering remain v4. Dependency evidence
can increase prompt size; its tokens and any behavioral effects are separate from
code elimination. No regex values or module-specific test advice are hardcoded.

Two other ideas were rejected before this run: filtering existing records removed
none from actual adaptive v4 contexts; keeping only the most recent repair pair
lost earlier observed behavior for modest savings. Neither policy is added.

`configs/module-elimination-dev-v5.json` specifies the same three development
modules × four arms × five repeats, 60 runs. Keep reset history, shared_full
support, prefetch, canonical-source-v2 coverage, model/decoding and per-run limits:
20 rounds, 5 stagnant rounds, 28 calls, 250000 tokens, USD0.25, 1800 seconds.
The USD15 sum of per-run ceilings remains inside the one cumulative USD200
campaign. Serial execution uses block SHA256("v5:" + target_file + ":" + repeat),
then within-block SHA256 of that string + ":" + strategy. Freeze tested source
and record its commit before any paid generation.

The primary efficiency gate stays module-macro adaptive/full mean total input
ratio below one under all admissible unknown-usage bounds. Coverage must remain
within five percentage points of full for both line and branch means. Conditional
source gate stays at least 10% reduction on adaptive's own actually sent incomplete
post-gain states, using module-macro ratios of source-token sums. Report original
statement deletion, formatting-only shortening, opportunity counts, no-opportunity
sensitivity, local complete-payload counterfactuals, actual input, output and cost
separately. Keep legacy_backward as a named secondary comparison.
Preserve context-instance, unique-state and active-request weightings, plus
all-arm matched-state populations, in the analysis bundle. The primary source
gate continues to use adaptive's own context-instance population; other weights
are reported sensitivities. Launch concurrency is explicitly one; retain
reasoning effort none, initial temperature zero, repair temperature 0.7 with
top_p 0.95, and max_output_tokens 2048 from v4.

All 60 planned results, refusals and no-gain outcomes stay in analysis; no
replacement seeds. This fourth disclosed development comparison uses the same
three modules, so a favorable result alone is not independent confirmation.
Held-out outcomes remain untouched, and formal generation remains unlaunched.
The original paper's numeric results remain trend references only.
