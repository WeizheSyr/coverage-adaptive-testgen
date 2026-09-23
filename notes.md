# Implementation evidence and decisions

- Source of requirements: docs/REDEVELOPMENT_PLAN.md; latest user permits algorithm redesign.
- Original sources and experiment artifacts stay untouched.
- Research comparison uses stable original line/branch targets; candidate failure coverage never enters accepted metrics.
- API credential exists in environment; never expose it to candidate execution or persist it in artifacts.
- Initial remote: git@github.com:WeizheSyr/coverage-adaptive-testgen.git, main=abfaca0.

## Verified progress

- Rebuilt core Conda environment: 89 tests passed, Ruff/mypy passed at that snapshot.
- Runtime fault review found and closed raw-response recovery, invalid usage, and
  cancellation slot/exception gaps; 15 fault tests passed after fixes.
- Actual Luna fixture smoke: one call, $0.0000631, all six line/branch targets,
  accepted suite stable and report reconstructed. Not the real benchmark pilot.
- Full CM+PY source snapshot now resolves all 509 modules (24 projects), 4,239
  methods and 424 predefined-complex methods. Full environment probes ongoing.
- Real LLMLingua-2 BERT source compression 66->41 tokens reproduced in clean Conda.
- User authorized autonomous completion while asleep; cumulative API ceiling unchanged.


## Code elimination v2 (2026-09-23)
User specifically prioritizes legacy code elimination. Actual v3 backward-only algorithm
must be distinguished from v4 weak closure. Saved flutils bump_version target tokens
1050->681 and statements39->13 demonstrate real elimination; logs do not establish
that reduced snapshots were dispatched. See docs/legacy-comparison-audit.md.
Actual sent audit:220 request records across88 runs,108 used context constructions,
63 constructed-unused; exact prompt matching separates these categories.

### First offline redesign cycle
Initial adaptive output dependency closure reintroduced all39 bump_version statement
heads. Removed transitive output-definition expansion: show exact reachable return
snippets separately with explicit missing-definition/effect caveat. Header criteria
no longer force whole-function reference. Compact omission/location markers reduce
overhead; original else separators retained to avoid misleading guard association.
Preserved offline-v1/v2/v3 diagnostic artifacts; final audit owner records finalv4.
Postgain20 contexts contain585 originalstatementheads; adaptive removes~58.5%,
legacy~62.2%. Provider performance not yet measured. User's code-elimination focus
is implemented as fixed support/dependency livecomparison, not auxiliarycompression.
