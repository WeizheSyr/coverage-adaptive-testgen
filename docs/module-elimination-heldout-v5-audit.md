# V5 held-out independent audit

**The frozen V5 method fails held-out confirmation.** Primary input passes, but
both coverage tolerances and the 10% conditional source-reduction gate fail.
There is **no actual original-statement deletion in any adaptive view sent on
these three held-out modules**. Keep runtime 91845ac and the complete result
artifacts as failed confirmation evidence; do not change thresholds or promote
the favorable input result into joint success. Root owns the method decision.

The independent executable audit and verification output are in
`artifacts/module-elimination-heldout-v5-independent-audit/`; detailed black
zero-acceptance failures are preserved in `black-zero-accepted.json`.
The script verifies all 60 expected IDs, their committed checkpoint checksums and
result equality, generation commit `91845ac215a7386b149fd6eae1f3b4e221281620`,
initial/final universe identity, all 63 gate provenance hashes, frozen comparison
implementation hashes, 459 exact request-audit joins and every unknown byte-bound.
Nonempty final suites have passed canonical-source-v2 executions with unchanged
original source. Empty accepted suites remain explicit valid zero coverage, not
missing observations. No tests were rerun and no API calls were made in this audit.

## Fixed gates and weighting

The three-module macro ratio of five-repeat mean adaptive/full input is
**0.976421**, with independently recomputed reservation bounds
**[0.933449, 0.976421]**. This is a robust input pass. Adaptive has 399,112 known
input tokens and 114 requests; full has 435,457 known tokens and 137 requests,
including one unknown Ansible input bounded by 10,059 tokens. The pooled ratio
[0.895842, 0.916536] is secondary and does not replace the macro weighting.

| Module | Full input | Adaptive input | Full/adaptive requests | Full/adaptive line | Full/adaptive branch |
|---|---:|---:|---:|---:|---:|
| PySnooper utils | 79,318 | 75,906 | 46 / 47 | 98.00% / 98.00% | 97.50% / 98.33% |
| Ansible jsonrpc | 77,778 + unknown | 87,556 | 35 / 31 | 96.83% / 98.05% | 98.75% / 100.00% |
| Black parse | 278,361 | 235,650 | 56 / 36 | 71.37% / 49.41% | 61.94% / 38.71% |

Ansible reverses the known-input direction: adaptive/full is 1.125717 on known
usage, but its bounds [0.996801, 1.125717] cross one, so the exact direction is
unresolved. The other two modules favor adaptive input. Full macro line/branch coverage is 88.733939% / 86.061828%; adaptive is
81.820182% / 79.014337%. Differences **−6.913757pp / −7.047491pp** fail both fixed
−5pp tolerances. The shortfall is concentrated in Black, whose line/branch
module differences are approximately −21.96pp / −23.23pp. These are engineering
confirmation gates, not formal significance or noninferiority tests.

## No genuine adaptive deletion

All 32 actually sent adaptive contexts account for 114 requests. Three views are
shorter, all for `Parser.addtoken@143`; each retains **31/31 original statement
heads**, reducing source from 436 to 415 local tokens. They are format/comment
reductions, not code elimination. They occur once in each of three successful
initial-admission Black runs and each is used by five later requests.

Adaptive's 17 incomplete post-gain contexts account for 65 requests. Original
statement removal is **0/283 context-weighted** and **0/1,122 request-weighted**.
Across all adaptive contexts it is 0/1,483 and 0/5,224 respectively. Independent
AST/line-map checks confirm these counts and all recorded target criteria remain
represented. Conditional source-token reduction is **1.605505%** under context,
unique-state and active-request weightings, all below 10%; all three modules are
eligible. Common user prompt reduction is only 0.484653%. Lower end-to-end input
therefore cannot be attributed to observed adaptive statement elimination here.

## Black failures occur before any elimination

Two adaptive Black runs accept no tests: repeat 1
`da1fcfda86f8fe9a811814ac`, and repeat 3 `0e937402ecb551e9fea37fbe`.
Both stop at five-candidate stagnation. Each sends exactly one source context
through five requests; its source text is byte-identical to the full original
237-line module, selected because uncovered module-level targets remain.
Neither run reaches a post-gain context, so deleted context cannot explain their
failures. This is a concrete temporal observation, not a causal attribution of
all adaptive/full differences to stochastic generation.

The saved errors show generated parser/grammar fixtures and expected behavior
being wrong: default converter assertions about node children, terminal/nonterminal
Leaf type confusion, tuple root objects lacking `used_names`, exhausted parser
stack `IndexError`, and expecting “too much input” where no exception or “bad
input” occurs. Repeat 1 has three assertion and two runtime failures; repeat 3
has four assertion and one runtime failure. Some individual tests pass, but each
candidate file contains at least one failure and none is admitted. The other
three adaptive Black runs each admit one file, then stagnate; their later source
shortening still removes no statement heads.

## Controlled legacy and decision boundary

Adaptive/controlled-legacy macro input is **1.133945**, with no unknown usage in
either arm. Module ratios are **1.420476** PySnooper, **1.095408** Ansible and
**0.885949** Black: this secondary input comparison reverses the favorable
aggregate development result. Legacy macro line/branch coverage is
76.335246% / 75.031362%; CFG is 69.380520% / 68.718638%. Adaptive's coverage being
higher than these secondary arms does not erase its primary full-source coverage
failure or establish a Pareto advantage.

Preserve both the favorable development gates and failed held-out gates. Any
algorithm investigation using these six development-plus-held-out modules now
uses development evidence; it cannot reuse the same held-out outcomes as fresh
confirmation. A subsequent method, sampling plan or acceptance rule must be
prospective. This audit does not authorize sealing or launching the formal matrix.
