# Shared warm-start suites: proposed mechanism experiment

Status: proposal only, 2026-09-23. No configurations, source code, seed suites, or API runs were created for this proposal. Cold-start end-to-end experiments remain primary. A shared warm start asks a narrower question: **given an identical existing test suite and uncovered targets, does source elimination improve incremental test generation?** It cannot establish lower total cold-start cost, and no improvement is promised.

## Existing implementation

`RunConfig.initial_tests` accepts a filename-to-source mapping. `GenerationRun.run` executes it through the stable original-program runner before constructing the first prompt, checks its coverage universe against the initial probe, rejects failed suites, and stores the resulting coverage as `initial_coverage`. The initial suite becomes part of every subsequently accepted suite and the final stable replay. Its serialized contents enter the run ID through the configuration hash. This provides the basic execution contract without changing the generation algorithm.

Use a fresh run, empty `history_seed`, the same seed bytes and source/environment fingerprints for every arm and repeat, and no messages or feedback copied from the seed-generating run. Current prompts use seed coverage but do not automatically insert the seed source as conversation history. If a later protocol elects to show existing tests, that is a separate common-arm change and must be frozen explicitly.

Module coverage and reduction opportunity are different. The scheduler selects the callable with most missing targets, with source-order tie breaking. A partially covered module can still select a wholly uncovered callable, producing no initial elimination opportunity. Record partial coverage of the selected callable, actual selected source text, retained statements, and fallback reason; do not infer reduction from module-level coverage alone.

## Deterministic historical seed option and verified inventory

The simplest retrospective rule is: for every module, take the **first accepted candidate file from the full-source arm, repeat 0**. The arm and repeat are fixed across all modules; never search other repeats or arms for favorable remaining branches. This is an exploratory reuse of development data, not a prospectively selected validation set.

The following existing canonical replays verify these complete-file prefixes. Coverage counts combine line and branch targets, not percentages of statements. Evidence is `artifacts/module-elimination-dev-v2-canonical-v3/<run_id>/result.json`, first `replayed_accepted_trajectory` entry; seed bytes are in the original v2 run's `accepted_suite.json`.

| Module | Full/repeat-0 run | First accepted file / round | Collected tests | Covered / universe | Incremental eligibility |
|---|---|---|---:|---:|---|
| `codetiming/_timers.py` | `45e8ee40c565247ff697caac` | `test_generated_0001.py` / 1 | 5 | 46 / 46 | Complete: no opportunity |
| `flutils/packages.py` | `7c4a64ae696fcee7e49909fc` | `test_generated_0001.py` / 1 | 49 | 230 / 230 | Complete: no opportunity |
| `string_utils/validation.py` | `bf45d463f9ec80ca66c049bc` | `test_generated_0000.py` / 0 | 9 | 210 / 219 | Partial: 9 remaining targets |

Prefix suite hashes, in table order: `3d8fc0c67fd443c8aa6e7d268460ebcfa1b77d00db2bdb39a89adc70616c3d5e`, `2f74ee6962f649324f7b32cef95fe088ee5f1915c23c82a430d9c2aba42a0705`, and `2da5d5f7a57fbb35c07d0581f1de86bd8b62619c1fa95e74b05fa7b93f8fdfef`.

Use the corrected canonical-source-v2 replays: the historical flutils initial probe had 228 targets while actual execution exposed 230. Historical counters are not an acceptable eligibility authority. Existing replay evidence is informative; an eventual warm-start campaign still requires fresh preflight under its exact frozen runner/environment.

This whole-file rule offers only one eligible module in the current development trio. It should not be changed independently for the other two after observing this fact.

## Optional globally fixed smaller seed, requiring a separate protocol

If a deliberately small initial suite is the intended mechanism condition, define it globally before executing any arm: select the first source-ordered top-level `test_*` function from the designated file above, retain its **entire parameterization**, imports, fixtures and non-test helpers, and remove other test functions. Do not trim parameter values or individual assertions according to coverage. Preserve original text and record a transformation manifest; unsupported test classes, cross-test references or dynamic collection become explicit preparation failures rather than hand-selected substitutes.

Static inspection identifies these first functions:

- codetiming: `test_add_accumulates_values_and_statistics`, lines 8–22; one undecorated function.
- flutils: `test_bump_version`, lines 29–30, with its preceding 18-case parameterization intact.
- validation: `test_string_and_full_string`, lines 7–12; one undecorated function.

These reduced seeds have **not been executed**. Their coverage and eligibility remain unknown; even a single parameterized function can remove most useful opportunities. `initial_tests` selects files, not pytest node IDs, so choosing “first collected item” would require another execution/configuration feature and is not available merely by passing the current field.

Choose the whole-file or fixed-function design before warm-start outcomes and retain the other as an explicitly separate condition if both are eventually investigated. Neither rule may be tuned until each module falls into a desired coverage band. For a broader prospective study, freeze a module list and seed-only generation policy beforehand, or use uniformly defined upstream-test prefixes with provenance. Never choose modules because adaptive or legacy already showed favorable reductions.

## Controls and reporting

1. Freeze seed provenance, selection rule, bytes, source hashes, canonical runner, environment locks and expected module list before arm runs. Preflight seeds through the sandbox, including stable coverage replay. Preparation failure, complete coverage and zero useful coverage are distinct recorded outcomes.
2. Use the same seed across full, CFG, legacy backward and adaptive arms and all independent generation repeats. Hold support, dependencies, target encoding, model settings, budgets and feedback/reset policy common. Keep legacy backward as a named arm; warm start does not imply its superiority.
3. Freeze per-run incremental budgets. Report seed-generation API calls/cost separately, including failed attempts leading to the chosen seed; include seed replay time in initialization. Reused historical generation costs are not new expenditure and must not be charged repeatedly or silently treated as free end-to-end work. Report both incremental cost and a clearly specified one-seed-plus-one-continuation total if making an application-level comparison.
4. Primary warm-start outcomes: additional canonical line/branch coverage above the same seed, remaining-target fraction covered, final whole-suite validity, actual incremental input/output/cache tokens, calls and cost. Report failures, no gain and unknown reservations. Do not average ratios with zero remaining targets.
5. Mechanism outcomes: actual sent source/statement reduction, complete-request local-token reduction, and accepted gain per call. Same-state source counterfactuals remain distinct from actual API expenditure. Compare arms within module and repeat; seeds shared across repeats are not independent seed samples.
6. Keep every planned module in the inventory. Complete modules contribute an explicit no-opportunity count and zero incremental work in the all-module application summary; conditional incremental analysis excludes them only with its denominator stated. Report both summaries. Separate “remaining coverage exists” from “selected context can actually be shortened.”

Recommendation: use the current three modules only for a labeled exploratory mechanism check after fixing a global seed rule and offline eligibility evidence. The verified whole-file option is presently a one-module comparison. A larger prospectively frozen set is necessary before interpreting warm-start results beyond these cases. Neither warm-start condition replaces cold-start results or resolves the observed v2 extra-call cost by itself.
