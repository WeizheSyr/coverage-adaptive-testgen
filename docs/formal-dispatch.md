# Guard-aware formal dispatch

`scripts/run-formal.py` routes the master manifest in its exact order through `GenerationRun` or `run_coverup`, serially, sharing one canonical ledger/model. It does not call the unguarded native CLI. The existing 480-cell draft is **still blocked**: this implementation does not finalize a method, clear flags, generate a freeze receipt or launch experiments.

## Validation boundary

All three top-level flags must explicitly be false: `dry_run_only`, `method_lock_required`, `protocol_finalization_required`. Missing flags fail closed. These are technical freeze conditions, not a request for new user authorization.

The finalized master manifest must reference an **external immutable receipt**:

```json
{"freeze_receipt": {"path": "/absolute/path/freeze.json", "sha256": "receipt-file-sha256"}}
```

The receipt is created after the actual runtime commit exists. This avoids a tracked file containing its own future commit hash. Candidate method provenance `91845ac` remains distinct from a later complete runtime commit that adds dispatch/report/bridge code.

Required receipt fields:

- `runtime`: actual clean `code_provenance()` commit and complete `source_files` mapping. Loaded code must match both; dirty checkouts fail.
- `matrix_sha256`: `stable_hash(manifest['runs'])`, binding every config, expected ID and master order.
- `campaign_sha256`, absolute `ledger_path`, `ledger_limits`, and exact canonical `prices`. The campaign argument must be absolute and equal the master manifest's canonical path. An existing ledger is required; validation never creates another. Current authorization bounds remain USD200, 10,000 calls, 100 million tokens and 30 days.
- `model`: exactly `{model: gpt-6-luna, reasoning: none, max_output_tokens: 2048, generation: {temperature: 0}, format_repair: {temperature: 0.7, top_p: 0.95}, store: false, concurrency: 1, tpm: 200000, retries: 2}`. These correspond to the shared runtime adapter; no per-arm model construction occurs.
- `projects`: absolute prepared project root → `project_hashes(root)` mapping; all current original files must match.
- `environments`: interpreter path → `environment_fingerprint(python)`. This uses pip freeze, Python/platform output and Conda metadata hashes, matching the generation engine's identity. Validation reads environments with bounded subprocesses; it does not import SUTs or run tests.
- `preflights`: every expected run ID → `{path, sha256}` of a normalized readiness attestation. Repeats may reference the same target/runner receipt. Each attestation must contain `passed: true`, exact `runner_kind`, `target_id`, `environment_fingerprint`, `project_fingerprint=stable_hash(project_hashes)`, `runtime_commit`, and a nonempty `evidence_files` mapping of original preflight artifact paths to hashes. Validation checks these identities and every underlying evidence hash. Producing truthful attestations from actual canonical/import/native readiness checks is a separate preparation step; the dispatcher does not manufacture them or infer readiness from a file's existence.
- `native_receipt_sha256` when native cells exist: hash of the pinned upstream source receipt. Each native config names that receipt and the correct upstream commit. Native expected IDs additionally verify the exact all-file project mapping used by `run_coverup`.

Native SUT dependencies must be tested in the eventual native interpreter before readiness attestation. Changing the candidate native environment to `adaptive-coverup-formal-v5` changes configs and native IDs, so regenerate the guarded proposal and then freeze it. The dispatcher does not edit that draft on its own.

Validation also checks supported runner kinds, unique IDs/counts, exact runtime config-derived IDs, whole-module engine targets, confined paths, Bubblewrap, model identity, valid per-run caps, matching source universes through linked preflight evidence, and positive campaign headroom. Remaining per-run ceilings (minus already accounted usage/reservations) must fit current dollar/call/token headroom. This is a conservative snapshot, **not an atomic reservation of the entire batch**: other processes can consume capacity, and every request still passes through the canonical ledger. Unused ceilings for already-terminal cells remain conservatively counted; a separate finalized continuation manifest can exclude those cells if this prevents resumption.

## Commands and side effects

Validation only:

```bash
PYTHONPATH=/path/to/frozen-runtime/src /path/to/conda/python scripts/run-formal.py \
  --manifest /path/to/final-master.json --campaign /absolute/canonical/configs/campaign.json --validate
```

This path creates no model, output directory or ledger; it does not read API secrets. A draft exits at the flag check before those operations. Use `--live --output /new/batch/path` only for a genuinely finalized manifest; the same checks run before model/output creation. This documentation does not unlock the existing draft.

A nonblocking ledger-adjacent `.formal-dispatch.lock` spans the full batch across every output root. A persistent `.formal-bindings.json` registry binds each run ID to its exact output path and config hash; concurrent or later attempts to send the same run into another output are rejected before creating that output or a model. Validation-only does not create either file. The dispatcher iterates the master order, so engine/native rows interleave correctly. It records a task before starting it, then a terminal artifact or explicit failure. Failures do not remove later expected cells. Earlier batch-status attempts are retained when resuming. `complete` means every expected cell was attempted/reconciled, **not every experiment succeeded**. External cancellation leaves the active task visible as running for a subsequent explicit resume.

Engine resumption always goes through `GenerationRun.run()`, which validates its checkpoint fingerprints and uses the existing durable request recovery behavior. Native directories with incomplete output are never automatically restarted: their failure remains explicit to avoid uncertain resends. A terminal native artifact can be reused only with matching run/config/project/upstream identity and a dispatch-side receipt binding the same frozen manifest. A terminal worker failure is retained as that native result, not converted to success or replaced by another run.

Native outputs remain `adaptation-result.json` with their native semantics. This dispatcher never fabricates engine-style coverage metrics. Canonical final replay and unified report reconciliation remain a separate postprocessing bridge.

## Offline verification

Injected fake runners cover guard ordering/no model or output creation, read-only campaign validation, source/environment drift, exact interleaving, engine checkpoint forwarding, native incomplete-output refusal, terminal reuse provenance and retained failures. These tests make no provider calls. No live dispatch was performed while implementing this component.
