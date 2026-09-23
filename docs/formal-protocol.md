# Proposed CM+PY formal experiment

The proposed mechanism experiment has **509 original modules × four context/
history variants × three independent repeats × two independent monetary budgets**:
12,216 runs. Per-module budgets are $0.01 and $0.03. Their summed ceilings are
**$244.32**. This is a proposed maximum allocation, not a cost estimate or a run
already performed.

The existing **$200 authorization covers implementation and verification pilots**.
It does not authorize this formal campaign, whose proposed allocation also exceeds
that ceiling before accounting for implementation spending. A separately authorized
formal campaign is required; no script here creates a ledger, raises a ceiling,
or initiates a model call.

## Generate and review the complete matrix

```bash
conda run -n adaptive-testgen python scripts/build-experiment.py \
  --output artifacts/benchmarks/formal-proposed-new.json
```

The default protocol is `configs/formal-protocol.json`. The builder verifies the
full environment manifest against its tracked SHA256, checks every selected SUT
file and Conda interpreter, and constructs valid `RunConfig` dictionaries. It
emits a new immutable JSON path with `dry_run_only: true`,
`requires_separate_authorization: true` and `launch_authorized: false`. These
remain true even for cheaper subsets.

The completed generation check is `artifacts/benchmarks/formal-proposed-v2.json` (v1 preserved):
509 modules, 12,216 configurations, $244.32 summed ceilings. It has not been run.
The file snapshots current implementation ledger headroom using read-only JSON
access. Charged usage and reservations for pending/unknown calls both reduce
headroom. An absent ledger yields unknown headroom and is not created. The
snapshot can become stale while other work spends budget; it never grants launch
authority and is not a reservation.

## Experimental units and controls

All budgets belong to whole original modules (`qualname: null`), matching the
CM+PY module unit. The four mechanism variants are:

| Variant | Source context | History | Dependencies |
| --- | --- | --- | --- |
| full-retain-prefetch | Full | Retain | Static prefetch |
| full-reset-prefetch | Full | Reset | Static prefetch |
| cfg-retain-prefetch | Coverage-guided CFG view | Retain | Static prefetch |
| cfg-reset-prefetch | Coverage-guided CFG view | Reset | Static prefetch |

Each repeat and each budget starts with an empty initial suite, no history seed
and no accepted tests copied from any other run. Provider cache usage is measured;
application responses are not reused across independent runs. Config identities
include variant, repeat and budget, so outputs cannot silently collapse repeats
or reuse a higher-budget suite as a lower-budget run.

The builder preserves original project/file/hash, module name, source-root
mapping, verified environment lock/probe provenance, and target-universe hash.
Ansible uses its `lib` source root; Black uses `src`. Their `project_root` and
`target_file` are rebased together for correct original-package imports. The
original vendored project root and file coordinates remain in `run_provenance`.
No source is copied or modified by matrix construction.

Per run: at most 20 generation rounds, 40 API calls, 100,000 accounted tokens,
600 wall-clock seconds, five stagnant rounds and two suite-stability executions.
All limits apply jointly; the first exhausted bound stops the run. Actual usage,
stop reasons, failed/unknown requests and coverage must remain in the result
stream. Primary paired comparisons share task, model, environment and budget;
project-level aggregation/clustering is required for uncertainty estimates.

Small monetary budgets may reject a request reservation **before any request**
when a module/context is long. That is a budget-stop outcome, not missing data to
silently discard. The formal pilot may motivate revised budgets, but changes
must be versioned before formal outcomes are interpreted. $244.32 is the sum of
per-run ceilings; provider billing anomalies or unknown calls remain separately
visible in the durable ledger rather than being concealed by the plan.

## Predeclared module complexity labels

The frozen method extraction includes all manifested methods, including nested
and async callables. A method is complex when its cyclomatic-complexity proxy is
at least 10 **or** its source span is at least 50 lines. A module is `complex` if
any manifested method is complex, `ordinary` if it has methods but none complex,
and `no_callable` if no methods were extracted. These rules precede formal
outcomes; `no_callable` modules remain in the matrix.

The generated plan's `target_metadata` is one record per selected module:
`{project, target_file, qualname, target_id, labels}`. Coordinates use the same
rebased project root and target file as RunConfig; `qualname` is null. Labels
include `complexity`, `suite`, and `benchmark_project`. Reporting joins records
on `(project, target_file, qualname)` and passes each `labels` dictionary to
`build_report(target_metadata=...)`. Every run's provenance also records its
module stratum. Missing result reconciliation uses all planned run IDs.

## Subsets and alternative budget proposals

```bash
conda run -n adaptive-testgen python scripts/build-experiment.py \
  --projects codetiming python-string-utils --repeats 1 \
  --budgets 0.005 0.015 \
  --output artifacts/benchmarks/formal-small-proposal.json
```

`--modules` selects exact import names; combine it with `--projects` to disambiguate
same-named modules. `--conda-envs` supports a rebuilt environment location. Unknown
or unverified selections, duplicate/nonpositive/nonfinite budgets, changed source
hashes, and existing output files are rejected.

For all 509 modules, four variants, three repeats and budgets $0.005/$0.015, the
summed proposed ceiling would be $122.16. This option is still **not authorized**
by being numerically below $200: that authorization belongs to implementation/
pilot work, and its remaining headroom also changes over time.

Before formal launch, freeze and verify the selected matrix, code commit,
model/decoding and price snapshot, initial-suite policy, repetitions, statistical
protocol, external-baseline scope and separately authorized campaign. External
CoverUp/Pynguin/compression/dependency experiments are additional planned tracks;
the $244.32 figure covers only this four-variant mechanism matrix.
