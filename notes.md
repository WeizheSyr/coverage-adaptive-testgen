# Implementation evidence and decisions

- Source of requirements: docs/REDEVELOPMENT_PLAN.md; latest user permits algorithm redesign.
- Original sources and experiment artifacts stay untouched.
- Research comparison uses stable original line/branch targets; candidate failure coverage never enters accepted metrics.
- API credential exists in environment; never expose it to candidate execution or persist it in artifacts.
- Initial remote: git@github.com:WeizheSyr/coverage-adaptive-testgen.git, main=abfaca0.
