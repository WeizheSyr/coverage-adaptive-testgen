# Guarded formal V6 candidate

This is a prospective480-cell preparation artifact, not a method lock, an
executed experiment, or a passed efficacy result. V6 development and the fixed
new three-project validation must be assessed separately. Formal remains
unsealed. No API calls were made to build or preflight this candidate.

The matrix preserves the exact24 modules across12 projects and the exact8-module
auxiliary subset (fourCM/fourPY, eight distinct projects) from V5-r2. Selection
seed `formal-aux-v5` and serial block/treatment seed `formal-order-v5` are
unchanged. No thresholds, repeats, source eligibility, order, or sample were
changed. Machine verification is in
`artifacts/formal-preflight-v6/matrix-audit.json`.

The master `configs/formal-candidate-v6/expected.json` contains288 core cells,
48 history cells,24 adaptive-native-support cells,48 demand/hybrid cells,
48 static-slice/LLMLingua2 cells and24 native CoverUp cells. Reused core references
remain explicit and add no duplicate runs. All456 engine configurations preserve
V5-r2 settings except the new `formal-candidate-v6` budget label and consequent
run IDs. Candidate generation runtime is
`8f8f0a414efac0f02f94f7eb85b155af86517de6`.

Native CoverUp configurations and24 IDs are unchanged from the unexecuted prior
draft. Its historical algorithm and own test admission remain distinct: the
common engine's new passing-test-subset admission does not wrap native CoverUp.
Native uses the verified `adaptive-coverup-formal-v5-r2` environment, and engine
Thonny retains `adaptive-sut-thonny-formal-v5`. Both retain the documented common
Jedi/Parso compatibility adaptation; no SUT/environment change was made here.

Each run retains12calls,125000tokens,USD0.15 and1800seconds; engine caps also retain
20rounds/5stagnant rounds. Total ceilings remain5760calls,60million tokens,USD72.
These are proposed ceilings, not a current headroom assertion or reservation.
Launch must use the canonical campaign and freshly verify its available capacity.

Every draft JSON preserves `dry_run_only`, `method_lock_required` and
`protocol_finalization_required` as true. The guard-aware formal dispatcher must
reject these drafts. Do not unwrap `native-coverup.json` into a native CLI to
bypass the draft. An external immutable freeze receipt and method/protocol
finalization are still required; this is a technical readiness boundary within
the user's existing authorization.

Fresh frozen-runtime preflight passed32/32 source/environment cells:24 engine
empty probes plus24 exact-source imports, and8 native imports,56 executions in
all. The resulting480-ID attestation map is
`artifacts/formal-preflight-v6/frozen-v1/preflight-index.json`. The evidence checks
original source hashes, imported `__file__`, stable canonical universes,
environment fingerprints and clean8f8f0a4 runtime identity before/after. Both
Thonny cells also exercise deferred dependencies and parsing. This proves these
readiness checks; it is not a complete formal-generation capacity or efficacy
proof. A separate fresh96-core-initial-payload audit also passed: all96 payloads
match V5-final byte for byte as serialized request objects, and all four arms
within each module are identical. Maximum initial reservation is60917tokens /
USD0.008382625, below125000tokens / USD0.15. Evidence is
`artifacts/formal-capacity-v6/results.json`. This initial-core check does not
guarantee every later history/tool/auxiliary request will fit; runtime limits and
final sealing checks remain necessary.

The builder's four JSON outputs were independently rebuilt byte for byte;
`artifacts/formal-preflight-v6/rebuild-proof.json` records their hashes. Rebuild
only into a fresh path:

```bash
PYTHONPATH=artifacts/worktrees/elimination-dev-v6/src \
/root/miniconda3/envs/adaptive-testgen/bin/python \
  scripts/build-formal-candidate-v6.py --output /tmp/formal-v6-new-draft
```

The copied preflight script, clean runtime receipt, complete evidence and logs
are under `artifacts/formal-preflight-v6/`. Prior V5-r2 candidate/preflight outputs
remain intact. Formal sealer/protocol work is coordinated separately; do not
reuse V5 method-equivalence claims for changed V6 engine/context code.
