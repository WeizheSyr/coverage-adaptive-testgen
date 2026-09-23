# Rendering-only development v4

Declared before v4 generation, after the complete v3 analysis. V3's actual input
gate failed even under favorable bounds for missing usage (module-macro adaptive/
full lower bound1.01634). It is not discarded or replaced. Coverage tolerance
passed and actual adaptive post-gain source reduction was13.66% on two eligible
modules. The next hypothesis is that fragmented presentation and markers consume
the remaining gains and impede interpretation.

V4 changes only the adaptive excerpt renderer: emit retained original lines in
source order, with one compact original-coordinate range marker per contiguous
block. Bounded output dependency selection, statement sets, source coordinates,
support/dependency policies, model and generation loop remain fixed. Original
statement removal and compact presentation are recorded separately. An existing
strict local source-token gate still selects the full source when smaller views
are unavailable. No general semantic-preservation/minimal-slice claim is made.

The planned matrix `configs/module-elimination-dev-v4.json` retains three development
modules × four arms × five repeats,60runs. Same20rounds/5stagnation/28requests/
250000tokens/USD0.25/1800seconds per run, USD15 summed ceilings under the canonical
USD200 ledger. All arms share the v3 compact target encoding, docstring-filtered
dependency summaries and canonical-source-v2 measurement. Never credit those
common changes to elimination.

Use concurrency1. V3's shared weighted limiter let small requests delay large ones;
serial run scheduling avoids simultaneous method competition for this capacity.
Hash-order module-repeat blocks and method order deterministically using the exact
matrix-generation rule, SHA256("v4:" + target_file + ":" + repeat), then SHA256 of
that string + ":" + strategy. Actual request times and cache usage remain recorded.
This scheduling change means cross-version wall/cost differences cannot isolate
rendering; primary comparisons are within v4, with known/unknown accounting intact.

The v3 primary efficiency definition remains: module-macro ratio of mean total
input per run, adaptive/full, including all planned repeats. Require a ratio below1
robust to unknown usage bounds to claim this engineering gate passes. Coverage
means must stay within5percentagepoints of full for both line and branch metrics.
Report pooled usage and module observations separately; request count alone does
not satisfy efficiency. Original legacy_backward remains a distinct comparison.

Source gate: at least10% reduction on adaptive's own actually sent incomplete
post-gain states against full views at identical states, module-macro of token
sums. Report all-arm pooled states, context and unique-state weights too. Show
opportunity and fallback counts for every module and the all-module sensitivity
where no-opportunity modules contribute zero saving. Report actual statement heads
removed and local complete-request counterfactuals separately from API billing.

All failures/refusals/zero-gain stops remain. No replacement runs or favorable
seed selection. This is another disclosed development iteration on the same
three modules; outcome-based iteration does not establish confirmation. Run only
after offline invariants and clean frozen checks pass. Held-out generation remains
unlaunched until the final method decision; do not use held-out outcomes to tune
the renderer. The formal protocol remains pending, within the original budget.
