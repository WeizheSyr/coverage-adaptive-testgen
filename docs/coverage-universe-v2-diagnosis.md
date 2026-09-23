# Coverage universe v2: compiler flags and original-source provenance

2026-09-23. The development pilot's raw results and frozen generation worktree remain unchanged. This diagnosis concerns the execution harness, not model behavior or generated test quality.

## Reproduced cause

All 12 development runs targeting `flutils/packages.py` recorded 228 initial targets and 230 final targets. The final universe adds original lines 55 and 132 without removing targets. Both lines belong to multiline annotated function signatures.

The installed SlipCover implementation has inconsistent compiler contexts:

- `slipcover/slipcover.py` declares `from __future__ import annotations`. Its `_add_unseen_source_files` compiles the original AST using `compile(tree, filename, 'exec')` without `dont_inherit=True`. That compilation therefore inherits postponed annotations from the coverage implementation even when the SUT does not declare that future feature.
- `slipcover/importer.py` has no such future declaration. Runtime instrumentation compiles the imported original module with its own source semantics, producing additional eager-annotation line events.

Direct offline evidence in the actual `adaptive-sut-flutils` Python environment: branch-preinstrumented original `flutils/packages.py`, compiled with `dont_inherit=True` and flags 0, yields 164 SlipCover line targets. Compiling the same AST with `__future__.annotations.compiler_flag` yields 162. The normal-only set is exactly `{55, 132}`; the future-only set is empty. The branch universe is unchanged. This reproduces the observed two-target drift without generated tests or API calls.

## Corrected measurement contract

Before pytest or any SUT import, compile each immutable copied original target in the actual SUT interpreter with SlipCover branch preinstrumentation and `dont_inherit=True`. This prevents harness compiler flags from leaking into the SUT while still honoring future imports explicitly present in the original source. Compilation does not evaluate annotations, import the module or execute its body.

Derive the canonical line/branch universe through the installed SlipCover code-target enumeration and the same configured exclusion rules. Persist compiler/source/universe provenance; successful and no-test results expose `details.measurement_schema = 'canonical-source-v2'`. Root owns those runtime provenance fields and final integration.

Runtime instrumentation supplies execution hits against that fixed original-source denominator. Targets absent from an unseen runtime report remain canonical and uncovered. Unexpected runtime targets are diagnosed and rejected, not silently intersected away. Raw runtime coverage remains available separately for auditing. Failed suites still contribute no accepted coverage. No reporter guard is weakened and no particular original line is manually added or removed.

Existing generation artifacts cannot acquire the new denominator merely by relabeling their fingerprints. Initial suites, accepted prefixes and final suites require explicit offline remeasurement with separate provenance. Historical generation budgets, API records and source checkpoints remain immutable.

## Focused regression evidence

Four new cases in `tests/test_execution.py` cover:

1. Normal multiline generator annotations: probe, unrelated passing test, import-only suite and executed stable suite have the same original universe; the annotation line is present before import and becomes covered on import.
2. The same source with an explicit future-annotations import: original declared semantics remain authoritative and the denominator stays fixed through the same transitions.
3. A module that raises on import and references an undefined annotation: probing succeeds without evaluating/importing it; import failure does not change the denominator or accept coverage.
4. A project-configured SlipCover exclusion: the excluded line stays absent from both canonical and runtime universes.

Tests assert unchanged original source and exact measurement schema. Ruff passes for the test file. Root is running the actual Bubblewrap regressions in its unrestricted execution context; final pass counts belong to that run. No paid calls were made for diagnosis or fixtures.


## Exclusion propagation regression

The custom project-exclusion fixture exposed a second integration issue: SlipCover exports `SLIPCOVER_EXCLUDE_LINES` only for its `-m pytest` invocation. Our script harness receives no such environment variable even when the CLI resolves project patterns. Root corrected the worker to read the same `slipcover.config.read_config()` table and pass `exclude-lines` / `exclude-also` to canonical enumeration. The custom-exclusion fixture remains unchanged. The multiline fixture's eager target is original return-annotation line 4 (confirmed by actual SlipCover code enumeration), not parameter-annotation line 3.
