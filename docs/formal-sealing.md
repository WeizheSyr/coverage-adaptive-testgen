# Offline formal protocol sealing

`scripts/seal-formal-protocol.py` assembles an external freeze receipt and publishes
`launch.json` only after the loaded frozen runtime's `formal.validate` passes.
It never creates a model, dispatches tasks, executes generated tests, changes the
candidate draft, or writes the campaign ledger. The actual campaign remains
subject to validation and request-level ledger limits when eventually dispatched.

Use a clean frozen runtime through `PYTHONPATH`. The utility itself may live in
the main repository: its bytes are separately included in the receipt. The runtime
receipt must exactly equal `code_provenance()` of the imported runtime, including
its clean status and complete source-file map. Runtime commits are supplied;
the original method is supplied explicitly with `--method-commit` as a full Git SHA.
The historical default remains91845ac for V5 compatibility; V6 must explicitly
pass8f8f0a414efac0f02f94f7eb85b155af86517de6. Both root decision and method
equivalence evidence must name that same SHA; changing the flag alone cannot
seal another method.
Additional orchestration changes require a new runtime receipt, explicit method
equivalence attestation, and fresh preflight; old receipts are never relabelled.

## Required root decision

The decision JSON contains:

```json
{
  "method_locked": true,
  "heldout_completed": 60,
  "heldout_expected": 60,
  "original_method_commit": "8f8f0a414efac0f02f94f7eb85b155af86517de6",
  "runtime_commit": "FULL_CLEAN_TOOL_RUNTIME_COMMIT",
  "rationale": "Root decision and interpretation, including unfavorable evidence",
  "original_method_provenance_path": "/absolute/original-clean-method-receipt.json",
  "validation_design_path": "/absolute/prospectively-declared-validation-config.json",
  "heldout_results_root": "/absolute/validation-results",
  "heldout_expected_path": "/absolute/configs/validation-launch.json",
  "heldout_completion_path": "/absolute/validation-results/batch-status.json",
  "heldout_gate_path": "/absolute/heldout-report/gate-audit.json",
  "heldout_analysis_path": "/absolute/heldout-report/analysis.json",
  "evidence_files": {"/absolute/each_referenced_file": "SHA256"},
  "method_equivalence": {
    "attested": true,
    "original_method_commit": "8f8f0a414efac0f02f94f7eb85b155af86517de6",
    "runtime_commit": "FULL_CLEAN_TOOL_RUNTIME_COMMIT",
    "rationale": "Explicit audited original-method versus tool-runtime equivalence",
    "evidence_files": {"/absolute/method-file-equivalence.json": "SHA256"}
  }
}
```

Every expected/completion/gate/analysis/method/design path and all60original
result.json paths must be included in `evidence_files`,
with a current exact hash. The completion artifact must list exactly the 60
original IDs reconstructed from the held-out configs, all `status=completed`.
Declaring 60 while providing only 21 completion records fails. Each actual result
must match its exact normalized config/run ID/config fingerprint and the entire
clean original-method fingerprint, including source-file hashes. A new method
name cannot relabel old-generator results. The prospective validation design
must declare the same full candidate method SHA and identical ordered configs.
Analysis and gate must describe exactly those60IDs, the exact protocol hash and
result root; gate provenance must hash-link the protocol, analysis and all60
results. Rehashed but mismatched methods, populations or analyses are rejected.
The stronger evidence contract also applies when the historical method default
is used; older hand-written decision examples need these added evidence links.
No gate threshold,
coverage outcome or favorable result is required: the root's method decision and
rationale remain explicit. The equivalence field is an auditable root attestation
backed by its supplied evidence; the sealer does not infer unchanged method code
from the current Git head or compare only a conveniently chosen file subset.

## Invocation and products

After the real held-out campaign is complete, use the newly frozen tool runtime
and its matching fresh preflight index:

```bash
PYTHONPATH=/absolute/frozen-tool-runtime/src \
/root/miniconda3/envs/adaptive-testgen/bin/python scripts/seal-formal-protocol.py \
  --method-commit 8f8f0a414efac0f02f94f7eb85b155af86517de6 \
  --candidate configs/formal-candidate-v6/expected.json \
  --preflight /absolute/fresh-formal-preflight/preflight-index.json \
  --runtime-receipt /absolute/frozen-tool-runtime-receipt.json \
  --campaign /root/SANER-2027/coverage-adaptive-testgen/configs/campaign.json \
  --decision /absolute/root-method-decision.json \
  --protocol-file docs/formal-protocol-v6.md \
  --protocol-file docs/formal-analysis-protocol-v6.md \
  --analysis-file scripts/analyze-formal-core.py \
  --analysis-file scripts/evaluate-elimination-gates.py \
  --output /absolute/new-formal-seal-directory
```

No actual seal is attempted while held-out completion is pending. The new output
must be outside the imported runtime and all SUT directories. Preflight must
match the complete ordered 480-cell candidate, exact runtime, all run IDs,
source/environment inventories and successful attestations. Runtime validation
rechecks actual projects/environments, prices, bounds, canonical ledger identity,
native upstream receipt, and worst-case remaining campaign capacity. Decoding
explicitly records generation temperature 0 and existing format-repair sampling
at temperature .7/top_p .95.

The receipt includes decision, protocols, analysis files, candidate provenance,
preflight evidence and method-equivalence evidence hashes. Dispatcher runtime
validation checks `evidence_files` again before launch; later changes invalidate
the seal. The byte-for-byte immutable `ledger-snapshot.json` hash is diagnostic provenance and is not required
to remain unchanged: future authorized spending must instead satisfy the same
ledger identity, prices and limits plus newly computed remaining capacity.

Output preserves `attempt.json`; successful validation adds
`freeze-receipt.json`, `validation.json`, and ordered `engine.json` (456),
`native.json` (24), `core.json` (288) config matrices. These subsets retain `dry_run_only=true` and are analysis
and inventory artifacts; dispatch uses the master `launch.json`, written last.
Only that validated master has all three draft guards set false. On validation
failure, `failure.json` records the reason and any already-written attempt receipt
remains; there is no launchable master and no overwrite/retry in that directory.
Choose a new directory for a corrected attempt.

Focused tests use synthetic 480-cell inventories and a fake validator. They verify
publication order, unchanged draft/ledger, accepted unfavorable evidence,
completion identity, provenance failure, runtime/equivalence mismatch, failed
preflight, insufficient-capacity failure and mutation during validation. They
perform no API calls; real sealing additionally executes the frozen validator's
read-only source/environment/budget checks.

V6 hardening is verified by18focused tests, including a new method bound through
all proof layers and six cases where rehashing incorrect observations/analyses
still fails. These are synthetic offline unit tests, not an actual protocol seal.
