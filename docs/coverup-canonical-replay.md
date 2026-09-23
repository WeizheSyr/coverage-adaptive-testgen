# CoverUp canonical replay bridge

`evaluation.coverup_replay.replay_coverup` derives original-source module coverage
from a stopped native CoverUp adaptation artifact. It makes zero model calls and
zero ledger writes. It is an offline evaluation adapter, **not** an engine
checkpoint converter or a new generation run.

## Inputs and validation

- Exactly one recorded `module_files` target; original project path and complete
  native source hash inventory must still match. Symlink inputs fail closed.
- `adaptation-result.json` must have the supported native adaptation track and
  reconstruct its original CoverUp run ID from config, source hashes and upstream
  commit. Recorded upstream receipt hash and commit must match the available
  receipt. All listed accepted test files must exist; extra Python suite files,
  duplicates and traversal paths are rejected.
- The common evaluator Python and its independently recorded environment
  fingerprint are mandatory. This can differ from CoverUp's historical Python;
  evaluation metadata records the distinction. Native package inventory and
  upstream source receipt are preserved. Historical interpreter/Conda-build and
  adapter-code fingerprints absent from native artifacts are explicitly unknown,
  not reconstructed from today's checkout.
- Original artifacts, source inventory, evaluator code and common environment
  must remain unchanged through replay. Output is a fresh `output/run_id`
  directory, outside both the original artifact tree and SUT; existing results
  are refused.

Native artifacts do not contain an externally signed checksum of accepted test
bytes. The bridge inventories and hashes the supplied immutable snapshot; it
cannot establish whether files were modified before this snapshot. The upstream
receipt proves recorded source provenance, not a fresh execution of CoverUp.

## Measurement and report semantics

Runner always uses `backend='bubblewrap'`, at least two stable-suite repetitions,
and requires `measurement_schema='canonical-source-v2'`. Empty initial suite and
final full saved suite must share the exact original-source target universe.
A failed final suite produces `valid=false`; accepted coverage is empty and the
failure execution remains available. No trusted-process fallback exists.

Candidate observations are unavailable, not zero: result `accepted_count=null`,
`candidates=[]`, `candidate_validity_scope='unavailable_native_candidate_observations'`,
`baseline_kind='coverup_native'`, and a provenance dictionary activate the
reporter's explicit native scope. Saved filenames and their file count are
reported separately. There is no claim that each saved file was an independently
validated candidate. Original run ID permits the canonical ledger's cost lookup;
native checkpoint cost/counters are never substituted for ledger accounting.
Original budget config, completion flag, stop reason and generation artifact are
preserved. Native timer is retained but marked incomparable with engine timers.
The projected report config has its own hash and remains algorithm specific;
automatic protocol matching to engine arms is not forced.

Prefixes are omitted unless supplied with a JSON manifest containing
`kind: attested_native_acceptance_order`, `native_artifact_sha256`, nonempty
`order_evidence`, `files` (each accepted basename once), and `test_sha256`
(filename to SHA256 of the UTF-8 saved source). This is a caller attestation;
its evidence reference remains auditable. Filename order is never silently
interpreted as acceptance chronology. Prefix executions do not assert native
admission criteria or positive independent gains.

## Commands and verification

Read-only historical validation:

```bash
/root/miniconda3/envs/adaptive-testgen/bin/python scripts/remeasure-coverup.py \
  artifacts/coverup-project-pilot-v2/adaptation-result.json --inspect-only
```

This passed: run `coverup-99bfd3d25eda62672964f447`, eight saved files,
`codetiming/_timers.py`, 22 original artifact references. Historical generator
validation under `a506148` is retained as historical evidence; this inspection
alone does not claim canonical sandbox execution under the new runtime.

Actual replay, from a frozen evaluator checkout (replace the fingerprint with the
independently recorded common SUT environment fingerprint):

```bash
/root/miniconda3/envs/adaptive-testgen/bin/python scripts/remeasure-coverup.py \
  /root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-project-pilot-v2/adaptation-result.json \
  --output /root/SANER-2027/coverage-adaptive-testgen/artifacts/coverup-canonical-v1 \
  --python /root/miniconda3/envs/adaptive-sut-codetiming/bin/python \
  --expected-environment RECORDED_COMMON_SUT_ENVIRONMENT_FINGERPRINT
```

Focused synthetic tests exercise immutable input validation, partial native run
preservation, honest missing candidate statistics, explicit prefix evidence,
canonical schema/denominator checks, invalid final replay, environment mismatch,
report integration, overwrite refusal and concurrent artifact mutation. They do
not replace an actual Bubblewrap replay; root executes that integration after
freezing source. No generated tests or API requests are produced by these tools.

## Executed integration evidence

Root replayed the preserved historical eight-file codetiming suite under frozen
`270b3f7`: canonical final coverage is 42/46 targets, line 90.47619%, branch 100%,
and stable replay passes. `artifacts/coverup-canonical-v1/` keeps the derived
result, independent ledger snapshot and pure report. The original run ID still
joins its 24 historical requests and USD0.002191235 known cost; replay added no
API calls. Candidate/accepted counts are NA and native file count is eight.
The recorded common evaluator fingerprint came from all matching v4 codetiming
results, checked for agreement before replay.

The first whole-tool check caught a report-scope regression affecting historical
engine remeasurement, corrected in `470e09b`. Its clean worktree then passed
306 tests with three artifact-only skips, plus Ruff/mypy; canonical and native
fake-broker integration were enabled. Frozen generation pilot `91845ac` is
unaffected by these separate evaluation changes.
