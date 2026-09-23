# Module-level code elimination pilot v2

Declared before any v2 paid generation. Development sample uses the three existing
pilot projects (codetiming/_timers.py, string_utils/validation.py, flutils/packages.py).
These are development modules, not a representative confirmation sample. Each full
module is one coverage/budget unit, with the same callable selector for all variants.

Four arms: full, v1 cfg, controlled legacy_backward, adaptive. Three independent
repeats per arm/module:36 runs. Each:20 generation rounds,5 stagnant rounds,
28 calls,250000 tokens,USD0.25,1800seconds. Aggregate run ceilingUSD9; canonical
USD200 campaign remains controlling. Same model, sampling, initial empty suite,
reset policy, static full-target dependency summaries and full-view support.
Only source elimination differs. Fresh candidate and stable whole-suite original
SUT execution are required. Keep every refusal, zero-gain run and failed task.

## Gates and measurements

1. Offline: all source-coordinate/map fixtures pass; no unresolved targets silently
   dropped. Show actual deleted original statements separately from AST formatting,
   selected-callable narrowing and support reduction. Compare identical remaining
   targets from actually sent historical contexts; report full/fallback cases too.
2. Live: report actual provider input/output/cache tokens, known+reserved costs,
   final original-module line/branch coverage, accepted/invalid tests and all stops.
   Show after-first-gain contexts separately: initial all-missing scopes may offer
   no elimination opportunity. Never count a constructed-but-unsent final view.
3. Development decision: aim for at least10% source token reduction on incomplete
   post-gain contexts and a decrease in complete request tokens at matched states;
   report fraction of opportunities with genuine statement deletion. For live
   utility, compare module-averaged final coverage (both metrics within5 percentage
   points of full as an engineering tolerance), plus total tokens. This small pilot
   cannot establish formal noninferiority or general superiority. If unsuccessful,
   revise using these development modules, preserve every iteration and retest.
4. Before selecting a final formal protocol, lock the method and evaluate new
   modules selected by source characteristics rather than generated outcomes.
   Held-out selection and thresholds must be recorded before their generation.
   Original paper numbers set neither acceptance thresholds nor target results.

A subsequent auxiliary-context experiment may evaluate support/dependency/header
compression separately. Do not attribute those savings to code elimination.

## Held-out selection (fixed before development pilot outcomes)

configs/module-elimination-heldout-selection-v2.json records the manifest hash,
eligibility rule and deterministic hash ordering. Excluding all three development
projects, choose modules with40–200 executable lines,at least8 branches and2methods;
first3 distinct projects under SHA256("elimination-heldout-v2:"+target_id) order.
Selected ansible.utils.jsonrpc,blib2to3.pgen2.parse, pysnooper.utils. These are new
projects relative to the first pilot. All happen to belong to CM; this does not
validate PY generalization. Same36-cell design and gates planned after methodlock.
No held-out generated outcomes are available at selection time. Preserve failures;
do not swap difficult modules after observing outcomes.

## Analysis clarification after launch, before aggregate outcome review

The10% reduction target above did not specify a weighting scheme. This ambiguity
is retained here explicitly; it is not retrospectively called preregistered. Report
module-macro ratios of token sums, request-weighted ratios and unique-state results
side by side. Post-gain modules with no sent elimination opportunity are NA and
counted explicitly. No selection of a favorable weighting establishes success.
The offline common-prompt metric includes the active user prompt only. Whole
serialized-request counterfactuals must retain system/history/tools and replace
only the exact active source view; they remain local estimates, not API billing.
Actual provider input usage and full-run coverage/cost are separate pilot outcomes.
Development gates are engineering decisions, not confirmatory hypothesis tests.
