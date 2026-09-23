# Requirements and evidence

Verified freeze: `c5a4dba` (clean detached worktree), 114 tests passed, Ruff and mypy passed on 2026-09-23. Real benchmark pilot is running; results are not yet conclusions.

| Gate | Verified evidence | Remaining |
|---|---|---|
| M0 | Independent Git; Conda exact locks and core clean reconstruction; offline CI definition; schemas/provenance | Hosted CI not yet observed |
| M1 | Actual Bubblewrap fixture runs; immutable original source; line/SlipCover branch IDs; final stable replay; pure reports | Completed |
| M2 | CFG/dependency/full contexts; static summaries/tools; gain-triggered reset; module-wide shared suite with callable selection | Completed |
| M3 | Atomic locked checkpoints, bounded concurrency, durable budget, retries/rate limits, crash/cancel/HTTP429 tests | Completed injected fault scope |
| M4 | Four mechanism variants; three dependency modes; actual offline LLMLingua2; sandboxed Pynguin | Historical CoverUp adapter and controlled-history preparation under review |
| M5 | Real fixture smoke, preregistered72-run method pilot at clean freeze | Pilot results, curves and recommendations |
| M6 | All24 project environments independently reconstructed;509/509 imports and denominators stable; source receipts unchanged | Formal matrix/manual/final audit |

Historical paper results are not substituted for new evidence. Full CM/PY experiment execution and manuscript revision are separate from platform readiness. Artifacts remain under ignored `artifacts/`; small inventories/locks are versioned.
