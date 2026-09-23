# Workspace Guide

Read memory/memory.md before working. Development specification: docs/REDEVELOPMENT_PLAN.md; progress: task_plan.md and docs/IMPLEMENTATION_STATUS.md. Parent workspace records provide historical context, but the package must run independently.

- This is an independent Git repository. Use explicit repository roots.
- User configured origin as git@github.com:WeizheSyr/coverage-adaptive-testgen.git. Use this remote for authorized pushes; do not change it without instruction.
- Use Conda for Python environments; environment definitions and locks will be added during development.
- Method redesign is allowed. Preserve original-program execution, stable coverage coordinates and independent result aggregation.
- Preserve historical outputs and adjacent reference repositories.
- Update this guide and memory after meaningful changes. Use subagents for useful independent work with non-overlapping ownership.

## Commands and invariants

- Development: `conda run -n adaptive-testgen bash scripts/check.sh`. Rebuild: `bash scripts/rebuild-env.sh <new-env-name>`.
- API implementation/pilot budget authorized: $200 cumulative, gpt-6-luna. Use one durable shared ledger, account unknown requests conservatively; never put keys in artifacts.
- Candidate code uses the fail-closed Bubblewrap runner. trusted-process is for hand-authored diagnostics only, never generated tests.
- Preserve independent initial/candidate/accepted measurements and final whole-suite replay.
