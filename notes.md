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
