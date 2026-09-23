# Original-source execution

`Runner(project_root: Path, python: str, timeout=30, *, backend="bubblewrap")`
provides `run(tests: dict[str, str], target_files: list[str]) -> ExecutionResult`,
`probe(target_files) -> Coverage`, and `stable_suite(tests, target_files, repeats=2)`.
The Python interpreter must belong to the explicit benchmark Conda environment and
include pytest and SlipCover. The caller can use `asyncio.to_thread` with bounded concurrency.

Each invocation copies original project files to a fresh directory, rejects symlinks,
and hashes copied and original files before/after execution. Hidden files/directories,
private-key suffixes, caches, virtual environments and artifact folders are excluded.
Benchmark manifests must still ensure ordinary source/resource files contain no secrets.
Tests import the copied original project (including `src/` layouts), never the reduced
LLM context. Collection is confined to supplied tests, with project pytest config,
conftest discovery and automatic third-party plugin loading disabled.

The production Bubblewrap backend requires working Linux user/network/PID namespaces.
It mounts only the dedicated Python environment and system runtime read-only, source,
tests and harness read-only, plus a writable output directory and private `/tmp`.
It creates private network/PID/IPC/UTS namespaces, drops capabilities, sanitizes the
process environment and uses process-group timeout cleanup. Memory, file-size, core
and open-file limits apply. Namespace creation failure returns `infrastructure`;
there is no automatic fallback. This is an OS isolation boundary, not proof against
kernel vulnerabilities or a complete cgroup-based aggregate process/CPU quota.
Host networking and generator credentials are not provided to the candidate.
The explicit `trusted-process` backend is for trusted offline fixtures only; it does
not provide filesystem/network isolation and must never execute model output.

SlipCover `--branch --source` JSON provides the actual executed/missing line and
branch sets, including unseen source files. Coordinates are project-relative original
file/line pairs and SlipCover branch endpoints; no CFG-arc approximation is used.
`probe` runs empty pytest collection without importing target modules. A target missing
from the tool report is an infrastructure error, not a zero denominator.

Only suites with collected tests, no failures/skips/xfails and successful execution
receive nonempty public `coverage.covered`. Failure coverage is retained separately
as `details.raw_coverage` for diagnostics and never accepted by this module.
`stable_suite` replays the complete proposed suite in fresh processes at least twice;
changing outcomes, counts or coverage yield `unstable` with no accepted coverage.
This detects observed instability; two passes cannot prove universal determinism.
The caller maintains initial/candidate/accepted suite membership and commits an
acceptance only after stable replay succeeds and adds coverage.

Outcome categories: syntax, import, collection, runtime, assertion, timeout,
no_tests, skipped (including xfail/xpass), infrastructure, unstable, passed.
Output is bounded and truncation recorded. Pytest/coverage reports are generated in
candidate-accessible process memory and output paths; this assumes ordinary generated
unit tests, not adversarial forgery of metric reports. Isolation protects the host;
it is not an attestation protocol for deliberately deceptive test code.

CoverUp's testrunner was inspected for the SlipCover CLI invocation pattern. This
implementation is independently written; no upstream source was copied.

## Verification evidence (2026-09-23)

Using `/root/miniconda3/envs/adaptive-testgen/bin/python -m pytest tests/test_execution.py -q`
with host Bubblewrap namespace permission: **20 passed in 4.35 s**. These exercised
the actual Bubblewrap/SlipCover/pytest path, not the trusted-process backend. Checks
cover exact hand-calculated branch endpoints, untouched static universe, zero-branch
NA, every ordinary failure category, xfail/xpass including strict XPASS, misleading
exception text, class/async original-source calls, stable-suite replay, failed-suite
coverage exclusion, bounded output, timeout/descendant absence, filesystem/env/network
canaries, symlink/path rejection and fail-closed missing isolation.
Ruff and mypy also passed for the execution module. Tool-level sandbox execution may
block nested namespace creation; that produces infrastructure failure rather than
bypassing production isolation. CI must provision working Bubblewrap namespaces.
