# Current status

- 2026-09-23: Implementation started on feat/m0-foundation from abfaca0. Full scope remains M0–M6 in docs/REDEVELOPMENT_PLAN.md.
- Conda adaptive-testgen created (Python 3.11.16); Linux exact Conda and normalized pip locks recorded. Independent adaptive-testgen-rebuild recreated and passed initial schema/runtime/model checks (4 tests).
- Foundation: package config, schemas, CI/check scripts, third-party provenance and requirement tracking. M0 still requires end-to-end integrated checks/review before tag.
- User authorized cumulative $200 API implementation/pilot ceiling on gpt-6-luna. No paid generation runs yet; shared durable ledger required.
- Context, runner, model/budget/checkpoint and benchmark modules are being integrated separately; do not treat uncommitted work as milestones. Root Bubblewrap integration: 18 cases passed. Context: 22 cases passed. Engine replay: 5 cases passed before latest review fixes.
- Known resolved setup issue: pip freeze included a Conda local build URL; scripts/lock-env.py normalizes version pins. Initial shell write used duplicated relative prefix and created no files; corrected before environment creation.
- Next: verified commits, remaining runtime/engine crash tests, actual benchmark environments, variants/reporting/pilot and complete requirement audit.
- Execution milestone: runner and 20 actual Bubblewrap tests verified; see 2026-09-23_execution.md. M1 full gate additionally requires pure aggregation.
- Context implementation: full/CFG/dependency and prefetch/demand/hybrid static provider, 22 scoped tests verified. Optional real LLMLingua environment validation is in progress; see 2026-09-23_context.md.

- User granted full autonomous completion while asleep; retain the $200 cumulative API ceiling and M0–M6 scope. No stage confirmations needed. New repository only; preserve reference code/paper/results.
- Real end-to-end fixture smoke completed: artifacts/live-smoke-v1, 1 accepted suite, all 6 line/branch targets, one Luna call costing $0.0000631 from ledger. Report recomputation/plots under artifacts/reports/live-smoke-v1. Development dirty provenance recorded; not research pilot evidence.
- Runtime/evaluation integrated: single campaign ledger, per-run reservations, idempotent response recovery, checkpoint integrity/environment/source checks, bounded scheduling, final replay and pure paired reports. Latest combined offline check: 105 passed, Ruff/mypy clean. Real fixture smoke spent $0.0000631; no project pilot yet.
- Pilot v1 preregistered: 6 methods across 3 projects, 4 mechanism variants, 3 independent repeats (72 runs), each max $0.15/12 requests/8 candidates. Complex strata are selected from pre-outcome manifest. Frozen clean generator commit required before launch.
