# coverage-adaptive-testgen

Python test generation with coverage-adaptive prompt context and auditable
original-program execution. Implementation in progress; no research performance
claims. Full scope: [redevelopment specification](docs/REDEVELOPMENT_PLAN.md).

## Development

Use Conda, never install project dependencies into base:

```bash
conda env create -f environment.yml
conda run -n adaptive-testgen bash scripts/check.sh
```

Rebuild the resolved Linux x86-64 environment independently:

```bash
bash scripts/rebuild-env.sh adaptive-testgen-rebuild
```

Conda exact package URLs and pip version pins live in `env-locks/`. Refresh both
when dependencies change. Other operating systems require separate lock records.
API credentials are read from the environment and never committed. Candidate
execution must not inherit those credentials. Development checks are offline
(no paid model requests); package installation requires network or cached packages.

## Status

See [implementation status](docs/IMPLEMENTATION_STATUS.md) and [task plan](task_plan.md).
Repository setup is not experiment readiness. Model availability smoke is not a
unit-test-generation pilot. Historical source and results remain external references.
