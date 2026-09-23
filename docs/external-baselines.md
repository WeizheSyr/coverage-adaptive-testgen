# Isolated external Pynguin baseline

`execution.external.PynguinRunner` executes the command produced by
`benchmarks.baselines.pynguin_command`, using pinned Pynguin **0.47.0**, DYNAMOSA,
a recorded search-time limit and seed. This is an actual external tool invocation;
it does not emulate Pynguin with the LLM generator.

```python
from pathlib import Path
from adaptive_testgen.execution.external import PynguinRunner

result = PynguinRunner(
    project_root=Path("prepared-project"),
    python="/path/to/conda/envs/adaptive-pynguin/bin/python",
    validation_python="/path/to/the/same/benchmark-conda-env/bin/python",
).run("package.module", ["src/package/module.py"],
      search_seconds=10, wall_seconds=30, seed=42)
```

Generation and validation interpreters are separate. Comparisons must pass the same
`validation_python` used by the LLM methods on that benchmark. Its original-source
SlipCover universe supplies the common denominator, even though Pynguin generation
uses Python 3.10. Omitting `validation_python` selects the Pynguin interpreter only
for standalone diagnostics; the result explicitly records this distinction.
Benchmark dependencies must be provisioned and locked in both environments as needed.
The committed generic Pynguin environment is proven on small handwritten fixtures,
not every CM/PY project.

The result contains unmodified generated test files, bounded stdout/stderr, exact tool
command/version, seed, source hashes, generation diagnosis and an independent shared
`ExecutionResult`. Whole-suite stable replay is delegated to `Runner`; Pynguin's
internal coverage is never substituted. `run(..., remeasure=False)` permits explicit
later `runner.remeasure(tests, target_files, timeout=..., repeats=2)`.

Both generation and replay use fail-closed Bubblewrap. The generator receives a
read-only original-source copy, read-only dedicated Conda runtime, private network,
PID/IPC namespaces, private temporary files and writable generated-output directory.
Its environment is rebuilt from an allowlist: no API keys are forwarded;
`PYNGUIN_DANGER_AWARE=1` acknowledges execution of the isolated SUT. Source layouts
under `src/` are supported. Hidden files, environment files, private-key suffixes and
symlinks follow the same source-copy policy as the shared runner. Filesystem hashes
are checked before/after; generated output symlinks are rejected. Candidate source
should still be curated to exclude secrets stored under ordinary filenames.

`wall_seconds` is an external end-to-end deadline across metadata preflight, generation
and replay, whereas `search_seconds` is the inner Pynguin search budget. The remainder
is split over the two replay attempts. Timeout kills the process group and private
PID namespace; it does not turn partial output into accepted coverage. Copying,
report parsing and process cleanup have overhead, so actual elapsed time is always
reported and an exceeded deadline invalidates successful-looking coverage. There is
no invented token budget for this non-LLM tool and no API use.

## Outcomes and validity

The installed upstream `generator.ReturnCode` defines 0 completed, 1 setup failed,
2 no tests generated and 3 final-metric failure. Signal, external timeout and missing
interpreter/sandbox are also explicit. A completed process with no output test files
is classified as no-tests. Test-file count does not imply collected/passing test count.
All generated tests remain available even when the shared suite is invalid.

Pynguin intentionally exports unexpected exceptions with `@pytest.mark.xfail(strict=True)`.
The shared policy rejects these as `skipped`, keeps their original code and reports
no accepted coverage. A declared/expected exception may instead be exported as
`pytest.raises`, which can pass normally. No assertions or decorators are removed
to inflate validity. Generation completion and shared validation success are recorded
separately.

An initial typed-branch fixture trial produced a skipped suite; subsequent trials
passed. Its first raw suite was not saved outside transient test output, so it is not
claimed as a retained result artifact. The later deterministic `return 1 // 0` fixture
reproduces and records the unexpected-exception/xfail path. These are integration
findings, not paper performance results or selected best-of-run measurements.

## Environment and verification

Official release metadata at [PyPI 0.47.0](https://pypi.org/pypi/pynguin/0.47.0/json)
was checked before installation: `Requires-Python: >=3.10,<3.15`. The selected
Python **3.10.21** satisfies it; no Python-version deviation was needed. Wheel SHA256:
`94d0c82f7271ced37f1132ef83e60d7a72365915cfe2922cdf9ecb46b1e3e5dc`.
Metadata, environment specification, exact Linux Conda URLs and normalized Python
package pins are under `env-locks/pynguin/`. Pynguin is 0.47.0; SlipCover is 1.1.0;
`pip check` passed. No OpenAI extra is installed.

```bash
bash scripts/prepare-pynguin.sh adaptive-pynguin --smoke
# A distinct environment name rebuilds using the committed locks:
bash scripts/prepare-pynguin.sh adaptive-pynguin-rebuild
conda run -n adaptive-testgen python -m pytest tests/test_external_baselines.py -q
```

The preparation script checks release compatibility before pip installation, preserves
existing locks, and the optional smoke saves timestamped JSON containing the original
fixture, generated suite, complete bounded logs and separate shared validation. It
uses the core Python 3.11 evaluator. A rebuild command is provided; a fresh Pynguin
rebuild has not yet been independently executed.

Verification on 2026-09-23: **9 actual integration tests passed in 7.26 seconds**, using
Bubblewrap and the provisioned Python 3.10 generator with the shared Python 3.11
validator. Coverage includes real generation, expected full line coverage on a
constant-return fixture, missing dependencies, no-callable-module diagnosis,
import-time timeout, env/filesystem/network canaries, missing-sandbox/interpreter
failure, preserved xfail rejection and stable `src/` coordinates. Ruff and mypy pass.
On hosts without the optional environment, integration fixtures explicitly skip;
setting `PYNGUIN_PYTHON` makes a missing selected interpreter a failure. Such skips
are not evidence that this external baseline has been verified on that host.

Recorded smoke: [`smoke-20260923T054922Z.json`](../env-locks/pynguin/smoke-20260923T054922Z.json).
The constant-return fixture completed and passed shared replay (1.028 s); the
unexpected-exception fixture completed generation but was rejected as skipped
(1.028 s), with its original strict-xfail decorator retained. Both preserved source
hashes and used `/root/miniconda3/envs/adaptive-testgen/bin/python` for shared evaluation.
The artifact contains zero API calls and explicitly labels this scope as handwritten
fixture integration rather than benchmark results.
