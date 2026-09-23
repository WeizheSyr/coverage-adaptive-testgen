# Final formal source-only preflight builder

`scripts/preflight-formal.py` prepares fresh evidence for the fixed 480-cell master manifest before paid dispatch. It performs **24 canonical empty + 24 canonical import executions**, and **8 native import checks** using the configured native clone. It never constructs a model, calls generation, reads a secret, or mutates a budget ledger. Existing evidence is not silently reused; failed attempts are preserved in separate output directories.

Status: builder implemented and offline contract-tested. Final clean runtime execution must be performed by root after committing/freezing the implementation. This document contains no final preflight success claim or formal generation outcome.

## Inputs and command

Required arguments:

- `--runtime`: clean frozen worktree containing the final Runner, native sandbox and runtime.formal implementation.
- `--runtime-receipt`: JSON with that runtime's exact `code_provenance()` object (`commit`, `source_files`, `dirty:false`), or a freeze receipt containing it under `runtime`.
- `--manifest`: complete master manifest whose480 rows contain `run_id`, `runner_kind`, `target_id`, and actual `config`, plus the preserved `target_metadata` source identities. It may still have launch guards enabled: preflight is not dispatch authorization. The native config must already select the intended isolated native clone; the builder never changes its Python path.
- `--output`: new directory outside the runtime and every SUT project. Existing directories are rejected to preserve all attempts.

```bash
/root/miniconda3/envs/adaptive-testgen/bin/python scripts/preflight-formal.py \
  --runtime /absolute/path/to/final-clean-worktree \
  --runtime-receipt /absolute/path/to/runtime-receipt.json \
  --manifest /absolute/path/to/formal-master.json \
  --output /absolute/path/to/new-preflight-directory
```

The builder prepends the selected runtime's `src` before importing project modules, verifies the imported engine path, checks the clean Git/source-files receipt, and repeats runtime/source/environment identities after all checks. It fails closed on mismatches. Root should run under normal permissions sufficient for Bubblewrap; no trusted-process fallback exists. Lack of sandbox capability remains an infrastructure failure.

## Exact checks and proof layers

All480 cells reduce to exactly24 engine target/environment cells and8 native target/environment cells. Conflicting target identities or a different cardinality are rejected. Every source target must resolve within its declared project and match target_metadata project/file/SHA before execution. The manifest is the sole selection authority; no result-based filtering or module replacement occurs.

Canonical checks use each configured common SUT interpreter and frozen Runner:

1. Empty suite yields `no_tests`, zero covered targets, and canonical-source-v2 measurement.
2. A hand-authored import test loads the exact `/project/<target_file>` copied original, compares `module.__file__` and file SHA, and passes.
3. Empty/import target universes match as exact sets; both source-integrity flags pass. Complete universe and coverage reports are retained, including structural zero-branch denominators.

Native checks preserve the historical SlipCover/pytest acceptance runtime. They copy original project source, verify the copy's whole-project identity, then mount it read-only through the existing `coverup_sandbox.sandbox_command`. The hand-authored test asserts the actual imported file equals the copied original's exact path and SHA. Thonny additionally imports `jedi.parser_utils` and `parso.python.tree` and calls `thonny.jedi_utils.parse_source` on a simple assignment, covering the known deferred dependency boundary. No shared canonical worker runs inside the native interpreter, so native SlipCover1.0.16 is not accidentally required to provide newer canonical APIs.

Native coverage JSON here only demonstrates native command completion; it is **not** shared canonical final measurement and cannot replace the later baseline replay. No tests are model-generated. Source files and environments are read-only; only fixture/evidence files within the selected output directory are written. Full project and environment fingerprints are checked again after execution, rather than relying solely on the selected file SHA.

## Dispatcher-normalized output

`preflight-index.json` stores:

- clean runtime provenance, manifest hash, all original project-file hash mappings;
- interpreter fingerprints using `runtime.formal.environment_fingerprint` (pip freeze, Python/platform, Conda metadata identities);
-32 evidence entries, whole-operation `identities_unchanged` and `passed`;
- a `preflights` map for every original run ID to `{path, sha256}`.

Each per-target `attestation.json` contains exactly the dispatcher-required fields: `passed`, `runner_kind`, `target_id`, `environment_fingerprint`, `project_fingerprint`, `runtime_commit`, and nonempty `evidence_files`. `project_fingerprint` is `stable_hash(project_hashes(original_root))`. Evidence hashes bind the master manifest, runtime receipt, executed builder script and complete per-target `evidence.json`. Each attestation also records selected source SHA. Multiple budgets/strategies/repeats may reference the same source/environment readiness evidence; this is reuse of an infrastructure check, not independent statistical replication.

Attestations are emitted only after final global identity checks. Any global drift sets every attestation to `passed:false`; individual execution failures remain false. Root must require the index's overall `passed:true` and exact480-cell map before embedding these references into the external freeze receipt. Dispatch independently revalidates hashes and identities; a successful preflight never disables launch guards or grants permission to spend.

The final freeze builder should copy the index's `projects`, `environments`, and `preflights` into its appropriately versioned external receipt after checking all required evidence, while keeping that receipt separate from the runtime Git tree. Do not recompute run IDs or rewrite configs solely to make evidence fit. Partial preflight directories without a complete passing index are not launchable evidence.

## Validation performed here

Three offline tests check exact imported-source/deferred fixture construction, refusal to overwrite evidence, and dirty-runtime refusal before reading the manifest or executing SUTs. Scoped pytest and Ruff pass. The actual56 sandbox executions remain a separate root-run validation step; this builder does not claim they have already passed.


## Actual root execution

Tooling runtimeacf2fa9 passes341tests/3artifact-only skips, Ruff/mypy; native
CoverUp integration passes4tests again in the corrected r2native environment.
The first fresh56execution attempt preserved a real common Thonny Parso/Python
compatibility failure (31/32cells passed); see formal-thonny-compatibility.md.
The same two dependency versions were corrected in new SUT/native Conda clones.

Fresh `artifacts/formal-preflight-v5-r2/preflight-index.json` now passes all32cells:
24engine×empty/import plus8native executions (56invocations), with all480run IDs
mapped to passing attestation files. Exact source/project/environment/runtime
identities remained stable. Both harnesses exercise Thonny's parser; native
coverage JSON and fixtures are hashed into evidence, not merely checked for existence.
The exact external preflight script is copied into each attempt's artifact folder.
These are readiness checks with no model calls or generated-test outcomes.
