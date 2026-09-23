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

## Continuation: failure diagnosed, new sealer implemented

The historical failure is **PYTHONPATH inheritance**, not cross-test mutation or
installed dependency drift: main `PYTHONPATH=src` exposes ignored
`src/coverage_adaptive_testgen.egg-info` to child pip freeze, adding the checkout
distribution. The historical regression fixture now clears only that inherited
variable using monkeypatch. The original six-file reproduction passes141 tests.
Frozen absolute PYTHONPATH checks match fresh3canonical+1native and formal12
canonical+1native environments. No production fingerprint gate or src changed.

New `seal-formal-paired.py` runs actual implementation verification, builds a
generation-disabled provisional seal, runs the frozen launcher's check-only, then
publishes final seal only on success. Launcher now binds implementation inventory,
verification/JUnit/protocol and rechecks actual SUT project+target hashes and all
evidence immediately before receipt/output/model creation. Independent review
found the missing actual SUT check; root fixed it and added drift negative tests.
Sealer+launcher+historical regression:60 passed/2.53s; Ruff/mypy pass.

Offline budget migration preview only:6202 used calls,18,012,026 accounted tokens,
USD1.879594115 actual +USD0.069362 reserved,45 unknown calls. Proposed administrative
caps20,000 calls/200M tokens retainUSD200 and original30-day start/limit. Preview
reported applied=false; no ledger/config changes. Formal worst-case7776 calls
cannot fit the old10,000-call total; final migration remains before actual seal.

Orchestrator now includes all576 actual-context exposures by treatment, module
and focused denominators, source+anchors+support, plus explicit NA for unsupported
non-AST structural deletion; independent review pending. Its mocked-stage tests
cover successful wiring, stage failure and unavailable native replay but are not
real formal endpoint evidence. Full mutable-tree check30290 started after these
changes; await terminal result. Final preflight assembly tool in progress under
paper_status. No formal seal/API has been executed.

Check30290 is now terminal EXIT0: **927 passed in116.65s**, Ruff passed and mypy
passed49 src files. This is the main-worktree integration check, not final clean
runtime attestation; preflight assembly files created afterwards remain outside
this collected test scope. Independent benchmark review also passed38
launcher/sealer/orchestrator tests with no remaining substantive blocker in those
components. The final preflight assembly and actual seal are still pending.

Integration committed and pushed as
`0b841a271aaa52ec2bfa7ab9fc711dc396d9f02a`; remote branch SHA independently matched.
This includes the earlier primary/control commit `a13309e`. Final preflight
assembler remains an uncommitted owned task under paper_status; do not assume it
was included in the927-test run or this Git release. All49generation src remain
unchanged; no paid experiment, limit migration or actual formal seal executed.

## Final preparation candidate

Since the preceding snapshot, administrative migration was applied and verified;
see memory/2026-09-23_formal_campaign_revision.md. No formal API was called.

The final preflight assembler now has16 tests and independent review. Its initial
native accepted_count>0 assumption was rejected against real artifacts (native
accepted_count isNA). It now verifies actual accepted test files/suite and exact
canonical-to-native origin hashes; all24 real components were checked read-only.
No historical count or measurement was rewritten.

Secondary statistics now also report direct Adaptive-minus-legacy and
Full-minus-prompt_only using72 existing pairs each, identical main bootstrap and
project weights. Original11groups/456edges and unique576-run totals remain
unchanged.23tests and independent review pass. These fulfill existing protocol
comparisons; no new primary gate or paid rows.

`docs/formal-paired-v1-protocol.md` is the execution-ready content incorporating
the already selected statistical rules, complete648 matrix and same-ledger
revision. Actual status still depends on a successful final seal receipt.
Next: commit this tooling, clean frozen worktree, full verification and real
preflight assembly, then construct/check/publish the seal. No actual seal yet.
