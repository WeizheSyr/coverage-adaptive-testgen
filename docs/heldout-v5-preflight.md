# Held-out v5 preflight (no generation)

Frozen runtime: `91845ac`, `artifacts/worktrees/elimination-dev-v5`. The three preselected modules remain exactly `ansible.utils.jsonrpc`, `blib2to3.pgen2.parse`, and `pysnooper.utils`; configurations and source are unchanged. No held-out generation or outcome inspection is performed by these checks. Launch still depends on the separate method decision and complete preflight.

## Offline initial capacity: passed 12/12

`artifacts/heldout-v5-preflight/capacity.py` imports only the frozen generation engine, uses `ReplayModel([])` and calls `prompt`, never run/generate. It constructs the exact repeat-0 configurations for all four arms from `configs/module-elimination-heldout-v3.json`; other repeats have the same empty history/coverage. The prospective budget-label change has no prompt effect. Four initial payloads are byte-identical within every module.

| Module | Input reservation | Including 2,048 output | Conservative USD reservation | Local complete payload tokens |
|---|---:|---:|---:|---:|
| ansible.utils.jsonrpc | 10,140 | 12,188 | 0.002291500 | 2,715 |
| blib2to3.pgen2.parse | 21,607 | 23,655 | 0.003724875 | 6,124 |
| pysnooper.utils | 7,625 | 9,673 | 0.001977125 | 2,174 |

All twelve pass input272k, TPM200k, per-run250k tokens and USD0.25. Reservation input is serialized UTF-8 bytes+512; prices use max(input/cache-write) plus full output reservation. Local o200k_base counts are neither bounds nor billed usage. First-request fit does not guarantee later requests fit cumulative budgets.

`capacity.json` preserves exact payloads/contexts, source hashes, prior canonical proof/manifest/script hashes, frozen engine identity, prices and ledger hash. Coverage comes from the previously successful v3 canonical proof, with exact unchanged source/project/module/interpreter identity checked. This does not substitute for fresh v5 canonical execution. The canonical ledger was read only and its hash remained unchanged; no run-output directory was created.

## Fresh canonical empty/import refresh

`run_preflight.py` verifies frozen91845ac and performs exactly two hand-authored checks per module: canonical empty coverage then an import-only test. The import must resolve to the copied original `/project/<target_file>` and match its SHA. It compares empty/import universes, previous canonical universe, no empty hits, canonical-source-v2 schema and original source integrity. It does not invoke a model or generate tests.

The agent-side first empty probe stopped at Bubblewrap NETLINK_ROUTE permission failure before SUT import. Preserved evidence: `artifacts/heldout-v5-preflight/agent-attempt/preflight.json`. This is infrastructure failure, not a module failure. Root subsequently completed the fresh execution successfully; preserve the failed agent attempt separately.

```bash
PYTHONPATH=artifacts/worktrees/elimination-dev-v5/src /root/miniconda3/envs/adaptive-testgen/bin/python artifacts/heldout-v5-preflight/run_preflight.py
```

Preserve the completed output; do not rerun the historical command against an existing artifact. The root execution wrote to the preflight directory directly; its actual output path below is authoritative. Expected prior universe sizes are98/133/84 respectively, but the fresh exact-set equality and import results—not those counts alone—determine readiness. No environments, source files, manifests or paid ledger state are changed. A successful preflight establishes construction/execution readiness only, not held-out coverage gains, efficiency or formal success.

## Root refresh completed

`artifacts/heldout-v5-preflight/preflight.json` now passes all six empty/import executions under91845ac. Canonical universe sizes98/133/84 match the previous exact sets; source identity, empty zero hits, import file/SHA and canonical-source-v2 checks pass. The blocked agent attempt remains preserved. This establishes offline readiness only; it does not claim held-out generation has launched or succeeded.
