# coverage-adaptive-testgen

Python unit-test generation with coverage-adaptive context, independent original-
program measurements, and auditable API accounting. The implementation includes
real CM+PY source/environment preparation and bounded project pilots. Formal
benchmark experiments have **not** run, and no superiority claim is established.
See [implementation status](docs/IMPLEMENTATION_STATUS.md), the
[development specification](docs/REDEVELOPMENT_PLAN.md), and [task plan](task_plan.md).

## Active code-elimination study

The v5 development comparison (60 runs, frozen `91845ac`) passes its declared
engineering gates: adaptive/full total input ratio lies in [0.857538,0.867098]
under audited unknown-usage bounds, with line/branch differences of -0.050/-0.107
percentage points. Earlier unsuccessful iterations remain part of the record.
The fixed three-project held-out validation is running; formal results are not
available. The current 480-cell formal candidate supersedes the larger historical
proposal and remains guarded until its final protocol freeze.

- [V5 decision and exact evidence](docs/module-elimination-v5-decision.md)
- [Actual code elimination versus controlled legacy](docs/code-elimination-v5-worked-example.md)
- [Fixed held-out protocol](docs/module-elimination-heldout-v5-protocol.md)
- [Formal candidate matrix](docs/formal-candidate-matrix-v5.md) and [analysis contract](docs/formal-analysis-protocol-v5.md)

## Install and verify

Run commands from this repository root. Use Conda; Linux candidate execution
requires Bubblewrap with working user namespaces and fails closed if unavailable.

```bash
conda env create -f environment.yml
conda run -n adaptive-testgen python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
conda run -n adaptive-testgen bash scripts/check.sh
bash scripts/rebuild-env.sh adaptive-testgen-rebuild
```

Resolved Linux x86-64 Conda/pip locks are in `env-locks/`; other platforms need
separate locks. Checks make no paid model calls. Installations need network or
cached packages. The package does not require an adjacent reference repository.

## Offline replay and live implementation runs

This replay uses a tracked handwritten fixture and saved replies:

```bash
conda run -n adaptive-testgen adaptive-testgen run configs/offline-demo.json \
  --replay configs/offline-replies.json --output artifacts/offline-demo-new
conda run -n adaptive-testgen adaptive-testgen status artifacts/offline-demo-new
```

For a paid implementation smoke, supply `OPENAI_API_KEY` through your existing
secret environment and use the canonical campaign:

```bash
conda run -n adaptive-testgen adaptive-testgen run configs/live-smoke.json \
  --live --campaign configs/campaign.json --output artifacts/live-smoke-new
```

Every implementation/pilot track shares `artifacts/api-budget.json`, resolved
relative to `configs/campaign.json`; the cumulative authorized ceiling is $200.
Do not create replacement ledgers to reset spending. Each run additionally has
its own call/token/cost/time bounds. API credentials are not passed to generated
tests. Reuse an output path only for an intentional compatible resume; preserve
prior artifacts and select new paths for independent repeats.

A reviewed RunConfig matrix uses `adaptive-testgen batch MATRIX.json --live
--campaign configs/campaign.json --output OUTPUT --concurrency 2`. Formal draft
matrices are refused by the live CLI; generating a matrix does not authorize it.

## Recompute comparisons

Reporting reads completed results and durable request accounting. Include the
expected matrix and scheduler status so failed or absent tasks stay visible:

```bash
conda run -n adaptive-testgen python scripts/report-results.py \
  artifacts/pilot-v1/*/result.json \
  --expected-matrix configs/pilot-v1.json \
  --batch-status artifacts/pilot-v1/batch-status.json \
  --ledger artifacts/api-budget.json --plots \
  --output artifacts/reports/pilot-new
```

The report exports per-run metrics, repeat variability, paired project-cluster
intervals, and optional predeclared metadata subgroups. Missing task records are
separate from measured coverage rows. Timing proxies are retained as evidence
but excluded from timing comparisons. See [evaluation](docs/evaluation.md) and
[operations](docs/operations.md) for provenance, recovery and accounting rules.

## Benchmark and optional external tools

[Benchmark instructions](docs/benchmarks.md) cover pinned downloads, project
locks, independent environment reconstruction, isolated import probes and frozen
manifests. The verified preparation covers 24 projects and 509 modules; it is not
a completed 509-module generation experiment.

```bash
conda run -n adaptive-testgen python -m adaptive_testgen.benchmarks.prepare \
  --sources artifacts/benchmarks/sources --download all --source-only \
  --output artifacts/benchmarks/cm-py-full-new.json
conda run -n adaptive-testgen python scripts/build-experiment.py \
  --output artifacts/benchmarks/formal-proposed-new.json
```

The builder requires the separately prepared verified environment manifest; a
fresh source download alone is insufficient. The [formal proposal](docs/formal-protocol.md)
is a preserved historical 12,216-run/$244.32 draft exceeding the current campaign
ceiling. It is superseded by the guarded 480-cell candidate above; do not launch
the historical matrix.

Optional tools use separate Conda environments:

```bash
bash scripts/prepare-pynguin.sh adaptive-pynguin --smoke
conda env create -f env-locks/compressor/environment.yml
conda run -n adaptive-compressor python scripts/prepare-compressor.py
```

See [external baselines](docs/external-baselines.md), [context](docs/context.md),
[CoverUp adaptation](docs/coverup-adaptation.md), and
[controlled history](docs/history-experiment.md) for their integration gates and
limits. To prepare historical CoverUp without relying on a neighboring checkout:

```bash
git clone https://github.com/plasma-umass/coverup.git artifacts/upstream-coverup
conda run -n adaptive-testgen python scripts/prepare-coverup.py \
  --upstream-git artifacts/upstream-coverup \
  --output artifacts/baselines/coverup-historical-new
```

This preserves a pinned source archive; installing/running the historical tool
requires its dedicated documented environment. Historical upstream behavior,
adapted live execution, and shared-harness variants remain distinct results.
