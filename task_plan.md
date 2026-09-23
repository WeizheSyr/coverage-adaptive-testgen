# Redevelopment implementation

Objective: implement the full REDEVELOPMENT_PLAN.md (M0–M6), not just a prototype.

- [ ] M0: independent repository, Conda rebuild/locks, schemas, offline CI, provenance.
- [ ] M1: original-program isolated runner, SlipCover targets, stable-suite evaluation, pure aggregation.
- [ ] M2: source/context strategies, static dependencies and summaries, replay-driven generation/session loop.
- [ ] M3: bounded scheduling, budgets, rate limiting, retries, atomic checkpoint/resume/fault tests.
- [ ] M4: mechanism/dependency/baseline variants, upstream CoverUp track, controlled-history experiment.
- [ ] M5: bounded real pilot, cost/coverage curves, failure report and repeat/budget recommendations.
- [ ] M6: pinned CM+PY manifest, strata, independent repeats/multiple budgets, reporting/manual and clean freeze.
- [ ] Completion: requirement-by-requirement evidence audit, clean rebuild, reviewed commits/tags and remote sync.

## Status
M0 in progress. Foundation implementation ongoing. User authorized $200 cumulative gpt-6-luna pilot budget; offline gates precede real runs. API model access was previously verified, not research performance.

## Errors
- Initial shell write used wrong relative prefix, failed before writing; retried at correct root.
- pip freeze emitted a nonportable Conda packaging file URL; normalized pins and clean rebuild passed initial checks.
