# Draft formal candidate matrix v5

**480 expected runs are now materialized, all draft-only.** Nothing was launched or unlocked. Existing user authorization remains valid; these are method-lock and protocol-finalization guards, not a request for new permission. `91845ac` is a candidate runtime during development, not a final method lock. The matrix implements the 480-run option without changing the fixed 24-module sample or using model outcomes to select the auxiliary subset.

## Files and verified schemas

- `configs/formal-candidate-v5/engine.json`: 456 actual `RunConfig` objects, top-level `dry_run_only`, `method_lock_required` and `protocol_finalization_required` guards. The existing engine batch CLI rejects live execution of this payload before constructing a model.
- `native-coverup.json`: 24 actual `CoverUpConfig` objects with the same top-level guards. Native CoverUp's current CLI accepts flags, not this JSON; **its CLI does not enforce these JSON guards**. The implemented `runtime.formal` dispatcher enforces the draft/freeze checks; it must be used after prospective finalization. Never unwrap the draft into live flags automatically.
- `expected.json`: all 480 unique expected IDs, runner kind, treatment, deterministic global order, exact configs, per-target source/environment identities and reused-control mappings.
- `auxiliary-selection.json`: immutable eight-module source-only subset and ranking rule.
- `scripts/build-formal-candidate-v5.py`: deterministic builder; refuses an existing output directory and performs no experiments, imports of SUT modules or API calls.

The builder imports `RunConfig` and `CoverUpConfig`, validates each actual schema, and uses the runtime's real identity formulas. Engine IDs hash the complete default-expanded config. CoverUp IDs include config, all prepared project-file hashes and upstream commit `130238ebedff38c7671a4a7d47fbea942f13b527`; changed source files require a new proposal identity rather than silently preserving IDs. Native projects and environments remain separate from the shared-harness mechanism.

## Allocation and reuse

| Treatment | Modules × repeats × additional arms | Runs |
|---|---:|---:|
| Core full / CFG / legacy_backward / adaptive | 24 × 3 × 4 | 288 |
| History full-retain / adaptive-retain | 8 × 3 × 2 | 48 |
| Adaptive native support | 8 × 3 × 1 | 24 |
| Adaptive demand / hybrid dependencies | 8 × 3 × 2 | 48 |
| Static dependency slice / LLMLingua2 | 8 × 3 × 2 | 48 |
| Native CoverUp | 8 × 3 × 1 | 24 |
| Total | | **480** |

The real runtime strategy for the treatment labelled `static_slice` is **`dependency`**, not an invented strategy name. LLMLingua2 uses the existing pinned model revision `5f0c82792b7ea14c6484e015b6a072009496b7f2`, compression runtime and cache from the verified extension configuration. It is a full-source compression arm with shared full support, not adaptive plus compression.

Reset/full and reset/adaptive controls are reused from the core cells. `expected.json` links these original IDs into the history 2×2 and auxiliary comparisons; they are not scheduled twice or treated as extra independent repeats. The history contrast changes history policy, native-support changes support only, and demand/hybrid changes dependency delivery only, relative to the core adaptive cell.

All engine treatments use whole modules, three independent repeats, canonical source environments, 20 rounds, five stagnation rounds, 12 HTTP attempts, 125,000 tokens, USD0.15 and 1,800 seconds. Shared settings are reset history, prefetch dependencies and shared_full support except where explicitly changed by treatment. Empty initial tests/history follow the actual config defaults. Native CoverUp has the supported 12-call/125,000-token/USD0.15 limits, 1,800-second timeout, one worker and three native accumulating passes. Its native stopping/acceptance mechanics are not claimed equivalent to the engine's 20-round/5-stagnation loop.

Total proposed ceilings: **USD72, 5,760 HTTP attempts and 60 million tokens**. These figures allocate nothing and make no claim about current headroom. All tracks must use the canonical campaign; unknown reservations and earlier runs remain charged to it.

## Fixed auxiliary selection and order

Within each suite, sort the fixed 24 targets by SHA256 of `formal-aux-v5:` plus the stable `target_id`; choose the first target from each distinct project until four projects are selected. No reroll, outcome filter, fallback filter or no-callable exclusion was used. The eight projects are distinct across suites.

| Suite | Selected module |
|---|---|
| CM | typesystem.tokenize.positional_validation |
| CM | tornado.util |
| CM | docstring_parser.numpydoc |
| CM | thonny.jedi_utils |
| PY | youtube_dl.extractor.ufctv |
| PY | py_backwards.transformers.formatted_values |
| PY | sty.register |
| PY | pytutils.rand |

The no-callable youtube-dl module remains selected. Structural NA and source-elimination opportunity are handled in analysis, not by substituting a more favorable module.

Global expected order hashes `formal-order-v5:<target_id>:<repeat>` into blocks, then hashes that string plus `:<treatment>` within each block. Engine/native files preserve their subsequence of the master order. Running the two files independently to completion would **not** implement the global interleaving; the eventual dispatcher must use `expected.json` and record actual order. Serial concurrency and equal decoding/output settings must be enforced by the future launch receipt.

## Rebuild and remaining launch requirements

From the repository root, build an independent proposal directory without changing the existing one:

```bash
PYTHONPATH=artifacts/worktrees/elimination-dev-v5/src \
  /root/miniconda3/envs/adaptive-testgen/bin/python scripts/build-formal-candidate-v5.py \
  --output /tmp/formal-candidate-v5-review
```

The only command supplied here creates draft JSON. There is no live launch command. The builder reads the fixed source selection, environment-verified manifest, canonical preflight, pinned compressor config and native source receipt; their provenance and target identities are preserved. Local absolute paths are preparation identities and need deliberate remapping/revalidation on another machine.

Remaining requirements before any paid formal execution:

- Lock the method/evaluator after the explicitly defined development/held-out decision and freeze statistical estimands, structural-NA/missingness rules and accepted formal criteria.
- Finalize the external freeze receipt and validate the implemented guarded master dispatcher, which checks draft status before model/client construction, enforces the common campaign and global order, and reconciles all expected IDs without success-only filtering. Current native CLI flags alone do not provide that protection.
- Verify native CoverUp dependencies for the eight selected SUTs. The verified `adaptive-coverup-formal-v5` clone preserves the original 61 package versions plus nine pinned runtime dependencies. All eight native source/hash imports and deferred Jedi/Parso imports pass; see `artifacts/formal-coverup-env-preflight-v5/results-clone.json`, `env-locks/coverup-formal-v5/`, and `docs/formal-coverup-env-preflight-v5.md`. Final-runtime-bound readiness attestations are still required. Preserve upstream receipt validation and native execution semantics. The canonical final replay/report bridge is implemented as a separate poststep; it does not alter native generation semantics.
- Revalidate all non-core runtime paths: demand/hybrid tool budgets, actual offline compressor/model availability on these sources, static dependency slicing, and native baseline timeouts. Initial v5 core prompt capacity does not certify later tool/history/compression requests.
- Reconcile actual campaign headroom after outstanding development, including calls/tokens/wall time and unknown reservations. Do not unlock the older 12,216-run draft or increase the global ceiling to fit this proposal.

Validation performed during construction: 24 fixed modules, 12 core projects, eight distinct auxiliary projects with 4CM/4PY, 456 engine plus 24 native configs accepted by their real validation methods, and 480 distinct computed run IDs. This is a concrete reviewable matrix, not completed experimental evidence.
