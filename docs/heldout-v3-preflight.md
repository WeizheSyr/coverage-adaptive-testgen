# Held-out v3 canonical preflight

Status: root retry passed all three modules using the same frozen runtime and
normal current permissions. No paid API calls, generated tests or source/environment
changes. The failed nested-sandbox attempt remains preserved below.

Verified evidence: `artifacts/heldout-v3-canonical-preflight/root-attempt-2/preflight.json`.
Canonical target counts: ansible98, blib2to3 133, pysnooper84. All six executions
passed their expected outcomes, exact empty/imported universe equality, schema,
zero empty hits and source-integrity checks. This is execution preflight, not
held-out generation or method effectiveness evidence.

The checked runtime is frozen commit `4bc4196` in `artifacts/worktrees/elimination-dev-v3`. The three modules are the previously selected `ansible.utils.jsonrpc`, `blib2to3.pgen2.parse`, and `pysnooper.utils`, using their recorded SUT Conda interpreters.

A minimal Bubblewrap availability command returned success, but the actual Runner's stronger namespace setup failed at the first empty probe:

```text
bwrap: loopback: Failed to create NETLINK_ROUTE socket: Operation not permitted
```

The runner returned `infrastructure`; no test code executed. Execution stopped immediately, as instructed. The unsuccessful attempt is preserved in `artifacts/heldout-v3-canonical-preflight/preflight.json` with runtime/manifest fingerprints and the complete execution result. Subsequent modules were not attempted.

Root can run the prepared hand-authored script in its unrestricted execution context, writing a fresh child directory and preserving the failed attempt:

```bash
PYTHONPATH=/root/SANER-2027/coverage-adaptive-testgen/artifacts/worktrees/elimination-dev-v3/src \
/root/miniconda3/envs/adaptive-testgen/bin/python \
artifacts/heldout-v3-canonical-preflight/run_preflight.py \
artifacts/heldout-v3-canonical-preflight/root-attempt-2
```

The script executes exactly two Runner measurements per module: the empty run used by `Runner.probe` (retaining its full no-tests/schema report), then a harmless hand-authored import-only test. It records both reports, asserts exact original-universe equality, `canonical-source-v2`, no empty-probe hits, successful import and original-source integrity. It preserves target source hashes and writes each module's result as it finishes; it never overwrites an existing preflight result. The script itself is fingerprinted anew for each attempt.
