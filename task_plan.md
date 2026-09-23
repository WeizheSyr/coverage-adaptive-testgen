# Redevelopment implementation

Objective: implement the full REDEVELOPMENT_PLAN.md (M0–M6), not just a prototype.

- [x] M0: independent repository, Conda rebuild/locks, schemas, offline CI, provenance.
- [x] M1: original-program isolated runner, SlipCover targets, stable-suite evaluation, pure aggregation.
- [x] M2: source/context strategies, static dependencies and summaries, replay-driven generation/session loop.
- [x] M3: bounded scheduling, budgets, rate limiting, retries, atomic checkpoint/resume/fault tests.
- [ ] M4: mechanism/dependency/baseline variants, upstream CoverUp track, controlled-history experiment.
- [ ] M5: bounded real pilot, cost/coverage curves, failure report and repeat/budget recommendations.
- [ ] M6: pinned CM+PY manifest, strata, independent repeats/multiple budgets, reporting/manual and clean freeze.
- [ ] Completion: requirement-by-requirement evidence audit, clean rebuild, reviewed commits/tags and remote sync.

## Status
M0–M3 integrated and checked in frozen c5a4dba (114 tests, Ruff, mypy). M4 baseline/history integrations underway. M5 preregistered 72-run real project pilot running from clean detached worktree. M6 all24 environment rebuilds and509 denominator checks passed; formal protocol/reporting handoff remains. One $200 ledger for every live track.

## Errors
- Initial shell write used wrong relative prefix, failed before writing; retried at correct root.
- pip freeze emitted a nonportable Conda packaging file URL; normalized pins and clean rebuild passed initial checks.

- Verification note: a resume test correctly refused during a concurrent Git commit; rerun in frozen worktree passed. An initial check mixed frozen PYTHONPATH with development tests and failed to import the newly added baseline module; corrected working directory and full114-test check passed.
