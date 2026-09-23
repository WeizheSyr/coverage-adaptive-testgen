# Workspace Guide

Read memory/memory.md before working. Development specification: ../REDEVELOPMENT_PLAN.md; workspace context: ../AGENTS.md and ../memory/.

- This is an independent Git repository. Use explicit repository roots.
- User configured origin as git@github.com:WeizheSyr/coverage-adaptive-testgen.git. Use this remote for authorized pushes; do not change it without instruction.
- Use Conda for Python environments; environment definitions and locks will be added during development.
- Method redesign is allowed. Preserve original-program execution, stable coverage coordinates and independent result aggregation.
- Preserve historical outputs and adjacent reference repositories.
- Update this guide and memory after meaningful changes. Use subagents for useful independent work with non-overlapping ownership.
