# Frozen v5 initial prompt capacity

**All 108 v5 initial requests fit:** 3 development modules × 4 arms plus 24 proposed formal modules × 4 arms. Within each module, all four exact initial payloads are identical, in both v4 and v5. This is an offline capacity check, not generation or efficiency evidence.

Construction used frozen `91845ac` (`artifacts/worktrees/elimination-dev-v5/src`) and separately frozen v4 `20bbfb6`. Neither frozen tree was modified. The v5 provider correction increases common dependency evidence, so all arms incur the same initial overhead; this is not an elimination saving.

| Population | Prompts | v4 largest total reservation | v5 largest total reservation | v5 largest USD reservation | Per-run ceilings |
|---|---:|---:|---:|---:|---|
| Development | 12 | 30,172 | 43,447 | 0.006198875 | 250,000 tokens / USD0.25 |
| Proposed formal | 96 | 57,301 | 60,917 | 0.008382625 | 125,000 tokens / USD0.15 |

Every row also passes input bound ≤272,000 and total reservation ≤200,000 TPM. Output reservation is 2,048 tokens. The largest formal request, `typesystem.json_schema`, has input bound 58,869 and total 60,917, leaving 64,083 tokens of first-reservation headroom under 125,000. Later requests, repairs and history can consume the remaining cumulative budget; this check does not promise they all fit.

## Common-fix overhead

All counts below use identical initial canonical coverage and original source per version. Dependency tokens are measured on the summary component; complete payload tokens include serialized JSON framing. They are local o200k_base estimates, not provider usage or reservation counts.

| Module | Dependency tokens v4 → v5 | Complete local payload v4 → v5 | Total reservation v4 → v5 |
|---|---:|---:|---:|
| codetiming._timers | 282 → 312 | 1,371 → 1,403 | 7,691 → 7,811 |
| flutils.packages | 2,344 → 3,186 | 5,862 → 6,765 | 22,186 → 25,109 |
| string_utils.validation | 1,276 → 5,684 | 7,974 → 12,605 | 30,172 → 43,447 |
| typesystem.json_schema | 7,767 → 8,521 | 15,393 → 16,341 | 57,301 → 60,917 |
| thonny.roughparse | 3,439 → 5,014 | 14,649 → 16,425 | 53,692 → 59,155 |
| docstring_parser.numpydoc | 3,654 → 4,582 | 7,459 → 8,572 | 27,709 → 31,231 |

The largest development increase is validation: +4,408 dependency tokens, +4,631 complete-payload tokens, +13,275 reservation tokens. Correctness repair has a material input overhead even though the first request fits. Subsequent live efficiency must be measured, not inferred from source deletion or initial feasibility.

## Exact evidence and reconstruction

`artifacts/prompt-capacity-v5/` contains `audit.py`, `v4.json`, `v5.json`, `compare.py`, `comparison.json`, and its byte-identical `comparison-rebuild.json`. Snapshots preserve exact payload/context, components, source identity, frozen engine path/hash, selected manifest/preflight hashes, development result hashes, prices, checks and per-module arm identity.

Formal coverage comes from the existing 24-module canonical preflight; its success and selected-manifest hash were checked, and all current selected source hashes matched. Development coverage comes from three preserved v4 initial results with empty covered sets; each entire current project hash mapping matched its original result fingerprint. No SUT imports or execution were performed here.

The audit creates `GenerationRun` with `ReplayModel([])` and calls only `prompt(Coverage.from_dict(...))`, never `run`, `generate` or a model client. No output-run directory was created. Canonical ledger hashes before/after construction matched; prices were read only. Price reservation uses max(input USD0.10/million, cache-write USD0.125/million), plus output USD0.50/million. Input reservation is UTF-8 serialized payload bytes +512, distinct from local tokenization; no cache discount is assumed.

Commands from the repository root (outputs refuse overwrite; preserve originals before any later audit):

```bash
CAPACITY_VERSION=v5 PYTHONPATH=artifacts/worktrees/elimination-dev-v5/src /root/miniconda3/envs/adaptive-testgen/bin/python artifacts/prompt-capacity-v5/audit.py
CAPACITY_VERSION=v4 PYTHONPATH=artifacts/worktrees/elimination-dev-v4/src /root/miniconda3/envs/adaptive-testgen/bin/python artifacts/prompt-capacity-v5/audit.py
/root/miniconda3/envs/adaptive-testgen/bin/python artifacts/prompt-capacity-v5/compare.py /tmp/fresh-capacity-comparison.json
```

This does not authorize or launch formal/held-out tasks, predict refusals or final coverage, or establish runtime cost/latency improvements. Proposed formal sampling remains unchanged; no module was dropped for capacity. Individual TPM fit does not imply absence of scheduling delay.
