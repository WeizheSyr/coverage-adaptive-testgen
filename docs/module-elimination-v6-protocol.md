# V6 six-module development protocol

Declared after the complete failed V5 held-out result and before any V6 model
calls. All six prior development/held-out modules are now development evidence;
none is treated as fresh confirmation. V5 and all previous artifacts stay intact.
The original paper's numbers remain trend references, not a target to reproduce.

## Changes and hypotheses

V5 held-out views made zero original-statement deletions; coverage failed the
predeclared tolerance despite lower input. Two distinct interventions follow.

1. All four controlled arms use common passing-test-subset admission. Original
   candidate code, outcome, test counts and validity remain unchanged in the
   record. A structured pytest report identifies top-level test functions whose
   complete setup/call/teardown phases passed. Any failing, skipped or xfail
   parameter excludes the entire function. Unsupported or ambiguous collection
   abstains. Imports, helpers, fixtures and surviving assertions remain verbatim.
   The selected subset must execute afresh and the combined accepted suite must
   pass at least two fresh original-SUT replays before any coverage is admitted.
   Original failing-run coverage never contributes. Record subset attempts and
   admissions separately from raw candidate execution validity.
2. Adaptive replaces all-predecessor closure with a criterion/control and bounded
   reaching-definition/effect evidence heuristic, and can render structured AST
   pruning using the historical guard-rewrite machinery. Preserve docstrings,
   explicit original coordinates and predicate provenance. Select a proposal only
   when it deletes original statement heads AND uses fewer source tokens than
   full. No format-only view qualifies as code elimination. Unsupported regions
   stay atomic; unresolved criteria fall back. This is prompt reconstruction,
   never execution of reduced SUT or a sound/minimal slicing claim.

These are simultaneous, disclosed development changes. Within V6 the admission
policy, dependencies and support are common across full/cfg/legacy/adaptive;
source selection differs. Do not attribute a V5-to-V6 change causally to either
intervention alone. Same-state offline source comparisons isolate rendering and
selection effects, not downstream generation outcomes.

## Fixed matrix, execution and budget

`configs/module-elimination-dev-v6.json`: six modules × four arms × five repeats,
120 runs. The three former development and three former held-out modules are all
retained. Reset history, shared_full support, prefetch, canonical-source-v2 and
original-SUT isolation remain common. No hand-written parser advice or module
specific exception is added. Native CoverUp is not part of this development
matrix and keeps its own admission algorithm in eventual formal comparisons.

Per-run limits remain20rounds/5stagnant rounds/28calls/250000tokens/USD0.25/1800s.
The USD30 sum of ceilings is inside the existing cumulative USD200 campaign;
preflight checks calls, tokens, dollars, unknown reservations and actual remaining
capacity before launch. The same canonical ledger is mandatory. Serial order is
the pair `(SHA256(b), SHA256(b+":"+strategy))`, where
`b="v6:"+target_file+":"+str(repeat)` is the literal string, not a digest.
Model gpt-6-luna, reasoning none, initial temperature0; existing format repair
sampling0.7/top_p0.95; max_output_tokens2048. Freeze and test code before launch.
The v6 budget label creates new run IDs; never resume an old ID with this method.

## Predeclared decisions and reporting

Retain previous gates unchanged: six-module macro ratio of repeat-mean complete
adaptive/full input below1 for all admissible unknown-input bounds; macro line
and branch differences at least-5percentagepoints; at least10% source reduction
on adaptive's actually sent incomplete post-gain contexts, using module-macro
ratios of context-instance token sums. Source opportunity counts and each
module's actual statement deletion must be reported. No-opportunity modules
remain in primary input/coverage and the all-module source sensitivity.

Report context-instance, unique-state and active-request source weightings;
original statement heads, guard rewrites, format contribution, complete-payload
counterfactuals, actual full-run provider input/output/cost, repair requests and
raw candidate validity separately. Include all120 cells, empty suites, refusals,
unknown usage and adverse modules. No replacement seeds or threshold changes.
Controlledlegacy remains a named secondary comparator, with both same-state
elimination and end-to-end results. Full remains the primary reference.

Passing development gates permits a new prospective validation decision, not a
formal efficacy claim. A source-only fresh-sample draft is prepared separately;
historical pilot exposure and full preflight must be checked before any claim of
untouched validation. Formal480 stays unsealed; its old tooling/preflight proofs
cannot be relabelled as evidence for changed V6 code.

## Offline implementation evidence before generation

The exact implementation, rather than a less-conservative exploratory prototype,
was checked on268previously sent contexts/42unique states. Evidence is
`artifacts/heldout-v5-elimination-diagnostic/implementation-v6-rows.json`.
On adaptive's prior incomplete post-gain states it deletes43/117statement heads
for flutils,0/117for validation,12/153for Ansible,3/93for Black and0/37for
PySnooper; codetiming has no such opportunity. These are offline context
occurrence counts, not new generated-run outcomes. Token effects include AST
formatting as well as deletion and must not be attributed wholly to elimination.
ActualV6 views must independently satisfy positiveheaddeletion andtoken saving.
