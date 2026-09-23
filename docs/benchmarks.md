# CM+PY preparation and independent baselines

The tracked CSVs are the **actual CoverUp CM (425 modules, 24 projects) and PY
(84 modules, 18 projects)** suites. They are not our offline fixtures. All 509
rows retain source project/module identities, including unprepared and excluded
rows. Preparation is not evidence that all environments work.

Sources:

- Evaluation: https://github.com/plasma-umass/coverup-eval/tree/f3173196b90181974b0b684600ffde42ac36672c
- Vendored benchmark sources: https://github.com/plasma-umass/codamosa/tree/17a4c2a2ecb40b60e32a7e4a437db03573612f11/replication/test-apps
- CSV and project-tree identities: `benchmarks/manifests/`. CSV SHA256 values are
  checked in code before use. `projects.json` records each vendored Git tree.
- Historical CoverUp: `130238ebedff38c7671a4a7d47fbea942f13b527`;
  reviewed adjacent CoverUp: `d9ca25b9282621d2779560f2be397ab0683a6733`.

## Download and freeze

From the repository root, in the explicitly selected Conda environment:

```bash
conda run -n adaptive-testgen python -m adaptive_testgen.benchmarks.prepare \
  --sources artifacts/benchmarks/sources --download codetiming \
  --output artifacts/benchmarks/cm-py-codetiming-v1.json
```

Use `--download all` for all projects. This fetches individual pinned project Git
subtrees and blobs, avoiding a full repository/history/results clone. GitHub
unauthenticated API rate limits can interrupt preparation; completed verified
files can be resumed with the same sources directory and a **new** output path.
No credentials are needed by the preparer. Each downloaded blob is checked
against its Git blob hash and recorded with SHA256. A changed existing file
causes an error rather than being overwritten. Symlinks/submodules are excluded
with explicit reasons. Receipts are stored inside downloaded source directories.

The frozen manifest resolves `module.py` or `module/__init__.py`, records source
hashes and original AST line positions, and preserves exclusions and missing
projects. It never overwrites an existing manifest. A package initializer with
no methods remains a valid module row; do not silently remove such modules from
module-level experiments.

Complexity strata were fixed before model outcomes: **decision complexity >= 10
OR source span >= 50 lines**. The syntax complexity proxy starts at 1 and counts
if/for/async-for/while/conditional-expression/except as one, Boolean operators as
operand-count minus one, comprehension generators and conditions, and match
cases minus one. Nested function/class bodies belong to their own scopes. This
is a disclosed syntax proxy, not exact CFG cyclomatic complexity. Source spans
include decorators, comments and blank lines. Every function/method, including
nested/async definitions, has its qualified name and original line bounds.

## Conda environments and compatibility

The emitted manifest contains a separate Conda preparation plan per downloaded
project. It prefers upstream `package2.txt`, then `package.txt`, matching the
historical artifact. It hashes the selected requirements. Plans are explicitly
`prepared_not_installed`; they are not locks or successful setup claims.

Historical pins may conflict with Python 3.11 or the shared harness. Do not reuse
the historical runner's silent `pip install ... || true` behavior. For each
project, preserve the upstream requirements, write a versioned compatibility
delta (package, old/new version, reason, validation), create its Conda environment,
run sandboxed import/coverage smoke checks, and export both `conda list --explicit`
and `python -m pip freeze`. Reconstruct a fresh environment and verify it before
marking the project ready. Distinguish dependency failures from generation failures.
The generator environment must not be installed implicitly into each SUT.

A frozen source manifest always reports `ready_for_experiment: false` until a
separate environment/coverage validation gate is available. An experiment run
must link its specific source manifest, environment locks, configurations and
code commit. Formal full-suite readiness must not be inferred from CSV download.

## Original CoverUp

`configs/baselines/coverup-historical.json` records the historical commit and
configuration. `adaptive_testgen.benchmarks.baselines.coverup_command` constructs
one pass. Historical evaluation used **three accumulating passes**, not three
independent repeats. Each independent repeat starts from a fresh initial suite;
all methods need the same module-level budget protocol for controlled comparisons.

Original CoverUp provides no native dollar-budget flag. An external process
wall-time limit does not enforce a dollar budget. Before paid use, implement
request-level accounting/reservations or use an independently enforceable provider
budget; record any modification as a transport/budget adaptation. GPT-6 Luna's
compatibility with historical CoverUp's LiteLLM/chat backend is unverified.

Historical CoverUp dynamically installs missing dependencies and passes the API
key to its process. Running it unchanged is not equivalent to our generator/runner
credential isolation. Dependency preinstallation and disabling dynamic installs
are controlled deviations that must be recorded. Keep official replication,
shared-harness baseline and our method as distinct tracks.

## Pynguin diagnosis

`pynguin_command` creates a DYNAMOSA invocation with seed and search-time limit.
Use a separate Conda environment. The configuration pins Pynguin 0.47.0
(Python 3.10 and published wheel SHA256); installation and benchmark compatibility
still require validation. Current upstream prefers Python 3.10. Set `PYNGUIN_DANGER_AWARE=1` only inside the
isolated runner, without generator/API credentials. Enforce an outer wall-time
limit covering setup, search and assertion generation: `maximum-search-time`
alone is not an end-to-end deadline. This comparison has no token budget.

Record stdout/stderr, raw exit status/signal, timeout and exported files.
`diagnose_pynguin` classifies setup failure, no generated tests and final-metrics
failure while retaining raw evidence. It does **not** turn tool completion into
valid-test or coverage success; remeasure exported tests with the shared original
SUT runner. Keep import/dependency failures visible. Official source:
https://github.com/se2p/pynguin .

## Licenses and artifact boundaries

CoverUp and evaluation modifications are Apache-2.0. CodaMosa replication code is
MIT. SUTs retain their own licenses; downloading them into ignored artifacts does
not change those licenses. Current Pynguin code is MIT, documentation CC-BY-4.0;
confirm the selected release's license. This implementation uses subprocess/API
interfaces and records provenance; it does not copy upstream algorithm code.

## Verified pilot environment subset (2026-09-23)

Three real upstream projects are prepared in `artifacts/benchmarks/sources`:
`codetiming`, `python-string-utils`, and `flutils`. Source manifest
`artifacts/benchmarks/cm-py-pilot-v2.json` preserves the earlier codetiming-only v1.
This initial pilot prepared 16 of 509 module rows; the later full source and
environment inventories below supersede its preparation status.

Each project has a separate installed Conda environment:

| Project | Environment | Verified smoke |
| --- | --- | --- |
| codetiming | adaptive-sut-codetiming | 2 benchmark module imports + Timer behavior |
| python-string-utils | adaptive-sut-stringutils | 4 benchmark module imports + email validation |
| flutils | adaptive-sut-flutils | 10 benchmark module imports + string conversion |

`benchmarks/env-locks/<project>/` contains `environment.yml`, Linux-64 Conda
explicit lock, full pip freeze and `compatibility.json`. All three use Python
3.11.16, pytest 8.4.2, SlipCover 1.1.0, and standard-library SUT dependencies.
Original sources are imported through an explicit read-only PYTHONPATH mount,
not installed or modified. Compatibility records enumerate every changed or
omitted historical `package2.txt` pin; the historical files bundle generator and
test tooling, whereas these environments contain only the SUT execution tools.
This is a controlled environment adaptation, not the original CoverUp image.

Reproduce the isolated import and behavior smoke with a new output directory:

```bash
conda run -n adaptive-testgen python benchmarks/probe_pilot_environments.py \
  --output artifacts/benchmarks/environment-probes-new
```

The script clears inherited environment variables before starting bubblewrap,
mounts only system libraries, the chosen Conda environment, read-only SUT and
writable probe output, and isolates network and process namespaces. No API key
is passed. Our host's older bubblewrap does not support `--clearenv`; the initial
failed invocation is preserved in `environment-probes-v1`, and successful
probes are retained in `environment-probes-v2` and script verification in v3.

Probe coverage includes the entire vendored project root, including code outside
the benchmark modules. Its summary only proves SlipCover execution works;
it is **not** a benchmark coverage result or denominator validation. Full upstream
test suites and all-project compatibility remain separate gates.

To rebuild each environment, use its Conda explicit file followed by its PyPI-only requirements
lock (with an unused name replacing `<environment>`):

```bash
conda create -n <environment> --file benchmarks/env-locks/codetiming/conda-linux-64-explicit.txt
conda run -n <environment> python -m pip install -r benchmarks/env-locks/codetiming/pip-requirements.txt
```

Raw `pip-freeze.txt` is retained for evidence but contains a Conda build-local
reference for pip itself. Reconstruct with `pip-requirements.txt`, which includes
only PyPI-installed packages; Conda-owned packages come from the explicit lock.

Clean reconstruction passed in `adaptive-sut-rebuild-check` using the committed
Conda explicit and PyPI-only locks. The three pilot lock sets are identical
(after excluding Conda header comments); all 19 import/behavior probes passed
again. Evidence: `artifacts/benchmarks/environment-probes-rebuild-v1`.

## Full CM+PY source preparation

All **24 projects and 509/509 modules** now have verified pinned sources. The
latest complete source manifest is `artifacts/benchmarks/cm-py-full-v4.json`;
`benchmarks/manifests/full-source-inventory.json` tracks its SHA256, all module
source hashes, method counts, project tree identities and requirements hashes.
There are 4,239 method records, including 424 predefined-complex methods. No
benchmark module was excluded or failed AST parsing on Python 3.11. This proves
source preparation, not runtime compatibility.

The bounded concurrent downloader can prepare the entire suite:

```bash
conda run -n adaptive-testgen python -m adaptive_testgen.benchmarks.prepare \
  --sources artifacts/benchmarks/sources --download all --source-only \
  --output artifacts/benchmarks/cm-py-full-new.json
```

`--source-only` omits top-level upstream tests/docs/examples and CI directories,
recording every omitted Git identity and reason in source receipts. Source,
package resources and metadata remain. Existing complete pilot downloads were
retained. This source-only layout supports the empty-initial-suite benchmark;
an experiment using original upstream tests requires the full source artifact
in a separate destination. Do not claim the omitted test suites were executed.

The v3 full manifest is preserved; v4 corrects requirement selection to honor
CSV source roots (`ansible/lib/package2.txt`, `black/src/package2.txt`). The
source module set is unchanged. Earlier v1/v2 pilot manifests remain immutable.

## Full-suite environment feasibility and explicit builder

`benchmarks/environment-feasibility.json` is a static inventory of all 24
projects, with original pin lists, candidate external imports, Python metadata,
and potential compatibility hazards. All historical environments pin pytest
7.1.2 and SlipCover 1.0.15, differing from the shared harness. PySnooper contains
a legacy `collections.Mapping` import (possibly protected by a fallback), and
flutils references `distutils` (supported by the selected Python 3.11).
Ansible includes OS/package-manager dependencies, py-backwards includes
`typed_ast` and transpilation tooling, and thonny/tqdm include optional editor/
notebook integrations. Import-name candidates are not verified package-name
mappings; no failed runtime behavior is inferred solely from static occurrences.

Recreate the static survey without importing any SUT:

```bash
conda run -n adaptive-testgen python -m adaptive_testgen.benchmarks.environments \
  --manifest artifacts/benchmarks/cm-py-full-v4.json \
  --sources artifacts/benchmarks/sources \
  --output artifacts/benchmarks/environment-feasibility-new.json
```

The same tool can install **one explicitly selected** project environment using
a curated versioned requirements file. It refuses existing environment names,
records commands/exit codes and output, runs `pip check`, exports Conda/PyPI
locks after success, and retains failure evidence. It never labels successful
installation as benchmark readiness; isolated imports, denominator validation,
and clean reconstruction remain required. It clears model credentials before
launching dependency tooling.

```bash
conda run -n adaptive-testgen python -m adaptive_testgen.benchmarks.environments \
  --manifest artifacts/benchmarks/cm-py-full-v4.json \
  --sources artifacts/benchmarks/sources \
  --install-project PySnooper --environment adaptive-sut-pysnooper-v1 \
  --requirements PATH_TO_REVIEWED_REQUIREMENTS \
  --output artifacts/benchmarks/environment-builds/pysnooper-v1
```

That initial survey preceded full environment preparation. The completed 24-project
environment gate and its evidence are recorded below; the static survey remains
a historical planning artifact.


## Completed full environment gate (2026-09-23)

**All 24 projects and all 509 CM+PY modules pass the environment gate.**
Each project has an independent Conda environment. Each environment was then
reconstructed under a new name from its explicit Conda and PyPI-only locks;
resolved package versions match exactly. All 509 module imports and SlipCover
probes passed again in reconstructed environments. Both checks produced
identical original-file line/branch target universes, not merely equal counts.
All downloaded source receipt hashes were reverified after these checks.

Authoritative artifacts:

- `artifacts/benchmarks/cm-py-environment-verified-v1.json`: full source/method,
  environment, original probe, reconstruction and stable-target evidence.
- `benchmarks/manifests/environment-verified-inventory.json`: tracked manifest
  SHA256, all 509 source hashes/runtime mappings, environment lock/probe hashes.
- `benchmarks/env-locks/full/<project>/`: 24 environment definitions, Conda
  explicit locks, PyPI-only requirements, raw freeze and compatibility deltas.
- `artifacts/benchmarks/environment-lock-index-v1.json`: selects the successful
  versioned preparation artifact for each project.
- `artifacts/benchmarks/full-reconstruction-v1/`: independent reconstruction
  logs, exact package inventories, module pytest output and coverage JSON.

The gate proves source identity, dependency import compatibility, isolated
execution/instrumentation, reproducible environments and stable coverage
coordinates. It does not imply complete upstream tests pass, APIs requiring
external OS services work, generated tests are valid, or the formal experiment
has run. `ready_for_experiment` remains false in the environment artifact to
require a separate frozen code/config/model/pricing/budget protocol.

### Explicit adaptations and retained failures

Runtime dependencies were selected from original setup metadata and module
imports in `benchmarks/runtime-dependencies.json`, then fully locked. Modern
shared-runner pytest 8.4.2 and SlipCover 1.1.0 replace historical generator-suite
pins. Setuptools 75.8.2 retains `pkg_resources` required by some historical SUTs.
No original source was patched, no runtime compatibility monkeypatch was added,
and no benchmark module was excluded.

All initial failures remain visible:

- `full-environments-v1`: initial probe supplied a file to SlipCover's
  directory-only `--source`; pytest passed but coverage export failed. The probe
  now supplies its parent directory and extracts the exact target file.
- `full-environments-v2/flutes`: parent-package import required
  `typing_extensions`; explicitly added 4.12.2 in a new environment.
- `full-environments-v2/py-backwards`: requested fork version 1.3.1 did not
  exist; corrected to published `py-backwards-astunparse==1.5.0.post3`, distinct
  from the ordinary astunparse distribution. Corrective preparation lives in
  `full-environments-corrections-v1`, using environment suffix `full-v2`.
- Original 16 pilot modules received separate per-target coverage probes in
  `full-environments-pilot-v1`; older pilot sources and environments remain.

### Repeat the workflow

Preparation and reconstruction scripts bound project concurrency to two and
record each install/probe failure. Dependency preparation has a 300-second
per-command limit and kills the process group on timeout; module probes run
without network or generator credentials in bubblewrap with a 30-second limit.
Every phase writes versioned evidence; choose new output directories/environment
suffixes for changed configurations.

```bash
conda run -n adaptive-testgen python benchmarks/build_all_environments.py \
  --output artifacts/benchmarks/full-env-new --environment-suffix full-new

conda run -n adaptive-testgen python benchmarks/rebuild_all_environments.py \
  --index artifacts/benchmarks/environment-lock-index-v1.json \
  --output artifacts/benchmarks/full-reconstruction-new

conda run -n adaptive-testgen python benchmarks/freeze_environment_manifest.py \
  --source-manifest artifacts/benchmarks/cm-py-full-v4.json \
  --environment-index artifacts/benchmarks/environment-lock-index-v1.json \
  --reconstruction artifacts/benchmarks/full-reconstruction-v1 \
  --output artifacts/benchmarks/cm-py-environment-verified-new.json
```

Reconstruction deliberately refuses an existing reconstruction environment;
use new names before repeating. The initial reconstructed names end in `-v1`.
The finalizer rechecks current source bytes and exact original/reconstructed
coverage coordinates. Missing/inconsistent evidence prevents a verified target.
