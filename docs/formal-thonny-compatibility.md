# Thonny formal compatibility diagnosis

The deferred `parse_source` failure is a **shared environment compatibility problem**. Both `adaptive-sut-thonny-full-v1` and `adaptive-coverup-formal-v5` currently install Jedi 0.17.2 and Parso 0.7.1. The native functional preflight exposed the issue; passing a shallow engine import does not establish that engine calls to the same function work.

Preserved failure: `artifacts/formal-preflight-v5/28-native_coverup/evidence.json`. Parso looks for `grammar311.txt`, cannot find it, and raises `NotImplementedError: Python version 3.11 is currently not supported.` Original `thonny/jedi_utils.py:46` directly calls `parso.parse(source)` without a grammar override or exception handler.

The original source already contains a newer-Jedi branch: versions outside 0.13–0.17 use `Script(code=..., path=..., project=...)`, `complete`, `infer`, and `Interpreter.complete`. Consequently a common dependency update can use existing SUT behavior without patching the SUT or injecting test advice.

Proposed exact pair: **jedi==0.19.2, parso==0.8.4**. The published Jedi metadata requires `parso>=0.8.4,<0.9.0`; downloaded wheel inspection confirms Jedi retains `jedi/parser_utils.py` and Parso includes `parso/python/grammar311.txt`. Evidence and verified wheel SHA256s are in `artifacts/formal-thonny-compatibility/candidate-wheel-evidence.json`. Sources: [Jedi 0.19.2 metadata](https://pypi.org/pypi/jedi/0.19.2/json), [Parso 0.8.4 metadata](https://pypi.org/pypi/parso/0.8.4/json).

This pair is a compatibility candidate, not yet a completed behavioral validation. Update both sides in **new cloned environments**, preserving both current environments and historical locks. Apply the same pins to every formal engine arm for both selected Thonny modules, and to the native CoverUp Thonny cell. Do not upgrade only native, downgrade only the shared runner, alter original source, or suppress the failed preflight.

Required validation before remapping draft IDs: pip dependency consistency; original-source `parse_source`, statement lookup, script completions, interpreter completions and definitions; canonical original-source coverage probes; pinned upstream CoverUp source and package compatibility; source hashes unchanged. Run the same functional probes in both clones. Preserve differences in non-SUT tooling explicitly. Clone paths and locks must become new config/environment identities, with new preflight attestations before formal launch.

Initial stage before the coordinated clone step: read-only diagnosis and wheel download/inspection only. No environment installation, SUT edits, API calls or experimental generation performed in this stage. The previous “31 of 32 preflight cells passed” remains preserved; this correction is an environment adaptation that requires new evidence, not retrospective deletion of the failed cell.

## Verified common adaptation

The proposed pair was then installed into new clones, with parent coordination:

- `adaptive-sut-thonny-formal-v5`, cloned from `adaptive-sut-thonny-full-v1`.
- `adaptive-coverup-formal-v5-r2`, cloned from `adaptive-coverup-formal-v5`.

Exactly two installed distribution versions changed in each clone: Jedi 0.17.2→0.19.2 and Parso 0.7.1→0.8.4. Both old environments remain intact. Neutral-environment `pip check` passes in both; locks, environment fingerprints and exact version differences are recorded in `artifacts/formal-thonny-compatibility/environment-records.json` and `env-locks/` beneath that artifact directory.

Actual original-source behavior passes in both clones: `parse_source`, `get_statement_of_position`, script completions with and without an explicit project, interpreter completions, and definitions. `jedi.parser_utils` does exist in 0.19.2, and the original statement-lookup wrapper succeeds. Both selected Thonny modules import. Evidence: `probe.py`, `probe-sut.json`, `probe-native.json`. This checks these concrete behaviors; it does not claim every Jedi API/input is compatible. The original jedi_utils source SHA256 remains `909779baa89ceb3749fefa156cd9e835d1cd0ffaae63ebab976a87d79f0e99ba`.

An initial lock collection inherited orchestrator `PYTHONPATH=src`, causing pip to discover the local coverage-adaptive-testgen distribution and report unrelated orchestrator dependencies absent from the SUT environment. That diagnostic is preserved under `env-locks/adaptive-sut-thonny-formal-v5-inherited-pythonpath-diagnostic/`. Clean subprocesses remove PYTHONPATH and run from a neutral directory; both resulting pip checks pass. No extra packages were installed to mask this diagnostic.

The prior draft remains untouched and is copied to `artifacts/formal-thonny-compatibility/formal-candidate-v5-before-common-fix/`. The builder now emits **`configs/formal-candidate-v5-r2/`** by default. All Thonny engine treatments use the new SUT clone, and all eight native-module treatments use the new native clone. The 24-module sample, eight-module subset, deterministic order, model settings and budget limits remain unchanged. The metadata includes actual new environment locks/fingerprints and retains prior environment provenance; old canonical checks are explicitly labelled pre-adaptation until fresh attestations replace them. Every output remains draft-only.

This is a common environment correction, not a native-only enhancement or source-elimination gain. Full fresh formal preflight and runtime-bound attestations must use the new IDs/interpreters. No paid formal generation was launched by this work.

Canonical shared-runner evidence is in `canonical-probes.json`: the new SUT clone passes empty-universe and two stable import-suite executions for `jedi_utils.py` (109 targets) and `roughparse.py` (671 targets), with unchanged universes. Attempting that *shared* runner in the native clone is explicitly preserved as a failed cross-harness diagnostic: historical native SlipCover lacks `slipcover.config`, which the modern canonical worker imports. This is not a Jedi/Parso or Thonny failure and is not masked by upgrading the native toolchain. Native generation retains its upstream harness; its generated suites require the separate canonical evaluator using the SUT clone. Fresh native functional preflight still uses the native subprocess path.

Draft identity audit: 45 Thonny engine IDs and 24 native IDs changed; the other 411 engine IDs remain identical. All four r2 JSON files reproduce byte-for-byte. The unchanged original proposal and copied backup preserve prior identities.
