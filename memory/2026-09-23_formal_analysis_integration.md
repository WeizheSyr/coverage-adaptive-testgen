# Formal analysis integration

Fresh validation and the 60-run prompt-only ablation are complete; their frozen
results remain unchanged. Formal648 generation has not started. The previous
reply summarized completed evidence; this continuation implements the remaining
analysis requirements before protocol sealing.

## Verified components

- `scripts/analyze-formal-paired-coverage.py` validates the 72 core-Adaptive/native
  pairs against raw endpoints, checkpoints, canonical replay, source/environment,
  provider requests and frozen runtime. Review fixes require preflight `passed is
  True` and bind the actual loaded implementation/helpers to the analysis freeze.
- `scripts/formal-control-statistics.py` computes the 11 control groups from all
  576 normalized engine rows. Invalid endpoints remain unresolved, never zero or
  successful-only. Production bootstrap is fixed to 20,000 / 20270901; main and
  auxiliary project order and streams match the primary kernel.
- `scripts/verify-formal-analysis-bundle.py` verifies clean runtime plus all
  tracked Python source/scripts/tests and runs the fixed analysis test files.
  JUnit must have positive test count and no failures/errors/skips. Its receipt
  proves implementation verification only, not formal outcomes or a full seal.
- Focused command: `PYTHONPATH=src /root/miniconda3/envs/adaptive-testgen/bin/python
  -m pytest -q tests/test_formal_analysis_bundle.py
  tests/test_formal_paired_coverage.py tests/test_formal_control_statistics.py
  tests/test_formal_paired_statistics.py`: **76 passed**.
- Ruff passed for the new scripts/tests; the bundle verifier passes mypy.

## Pending work and ownership

- benchmark_audit: raw576 normalizer plus negative tests.
- code_status: formal offline orchestrator and terminal/raw population validation.
- paper_status: concrete analysis handoff and fresh-completion Vault staging.
- Root: integrate/review, verify complete implementation in a clean frozen runtime,
  assemble genuine final preflight and analysis evidence, then same-ledger limit
  migration and protocol seal. Current canonical ledger/limits remain unchanged.

Full integration check session36182 ended: Ruff and mypy49 passed;
**873 passed, 1 failed in116.57s**. The failure is the optional preserved V8
artifact loader (`test_preserved_v8_artifacts_loader_and_bounds_regression`),
which rejects `Canonical environment differs`. Unlike clean worktree checks,
the main tree has those historical artifacts, so this test runs rather than
skipping. Root assigned read-only environment drift diagnosis to paper_status;
do not weaken the loader or rewrite historical evidence to obtain green checks.
This mutable-tree check is not the final clean runtime verification and does not
cover later concurrent edits or the four added bundle tests.

Independent review found inherited `PYTEST_ADDOPTS` could silently select fewer
tests. The verifier now removes that variable and `PYTEST_PLUGINS`, disables
third-party plugin autoload, overrides config addopts, and checks that every fixed
test file has actual JUnit cases. Four additional cases passed (14 verifier tests).

Fresh-completion Vault staging was reviewed and installed by the root through
`python3 artifacts/fresh-validation-completed-vault-stage/guardedinstall.py --apply`:
all eight original/staged/evidence hashes passed, followed by
`INSTALLED_VERIFIED 8`. Previous contents are backed up in the staging directory.
The new report separates fresh system-vs-CoverUp results from the same-state
legacy diagnostic and prompt-only ablation; no claim of actual fresh legacy API
coverage is made. `docs/formal-paired-analysis-handoff.md` describes remaining
integration and sealing steps.

Follow-up: paper_status reports all six historical canonical environment hashes
currently match the frozen native protocol, and the failing test passes alone
(1 passed/2.86s). Persistent environment drift is not established; test-process or
transient interference is still under read-only diagnosis. The hardened verifier
environment (plugin autoload disabled) ran all four completed analysis test files:
**80 passed** (one harmless unknown asyncio_mode config warning). Raw576
normalizer was delivered with27 new tests and real60 endpoint schema checks;
its full CLI/integration is still being reviewed, not yet a formal raw proof.
