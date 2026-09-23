# Independent formal readiness audit, v5 r2

**The fixed candidate matrix and linked readiness evidence pass independent checks. The experiment is not sealed or launched.** Held-out generation was still running when this audit began; no held-out comparative outcomes were read. Its completed decision and prospective sealing remain the root agent's next boundary.

Machine-readable evidence: `artifacts/formal-readiness-v5-final-audit/results.json`, produced by the accompanying `audit.py`. It records exact Git tree file equivalence, manifest/protocol/preflight/capacity hashes and underlying validation evidence hashes. This audit performed no API calls or SUT execution.

## Method identity

Exact Git-object comparison verifies generation commit `91845ac215a7386b149fd6eae1f3b4e221281620` against formal tooling `acf2fa90878bddb636a3e93026ed831608aba281`. All files under `src/` are byte-identical except:

- `evaluation/coverup_replay.py`: canonical native-result replay tooling.
- `evaluation/report.py`: reporting behavior.
- `runtime/formal.py`: guarded formal dispatch.

The engine, source strategies, dependency provider, model transport and original execution implementation are unchanged. The result file contains both hashes for every source file, not merely a claim based on commit titles. Common Thonny environment adaptation is a separately recorded environment change; unchanged code does not erase that adaptation.

## Matrix and sample checks

The audit independently reconstructs the original project/module hash ordering and complex/noncomplex selection from the full source inventory, then exactly matches all 24 selected modules. It reconstructs the auxiliary `formal-aux-v5:<target_id>` ranking and matches all eight selections, four CM and four PY across eight distinct projects. None of the six development/preselected-held-out projects appears. No result, gain, fallback or no-callable filter is used.

There are 480 distinct config-derived IDs: 456 engine and 24 native. Actual `RunConfig`/`CoverUpConfig` validation passes; native IDs include the pinned upstream commit and exact prepared-project files. The engine/native files exactly match their subsequences in the deterministic master order. All engine targets remain module scope. Source hashes match the fixed sample. Common caps are USD0.15, 12 requests, 125,000 tokens and 1,800 seconds, giving USD72/5,760 calls/60 million tokens as proposed total ceilings—not a reservation or statement of available headroom.

The 288 core cells and each 24-cell auxiliary treatment are present, including both 24-cell history retain arms and both 24-cell dependency modes. Existing core controls are reused by identity, not treated as extra independent runs. All draft guards remain active.

## Readiness evidence links

`artifacts/formal-preflight-v5-r2/preflight-index.json` reports 32 passing target/runner cells from 56 execution checks and maps every one of the 480 expected IDs to a hashed attestation. The independent audit verifies the index's manifest hash, all attestation hashes, target/runner identity, project fingerprints against current prepared files, environment fingerprints against the preflight snapshot and every underlying evidence-file hash. It does not replace those actual execution checks with inferred success.

`artifacts/formal-capacity-v5-r2/results.json` has 96 passing initial core payloads, all 96 exactly matching the previous frozen-v5 payloads. Every linked provenance hash verifies. Thus the common Thonny environment correction does not change those constructed initial prompts. This checks initial core capacity; later histories/tools/compression and native prompts remain governed by their runtime limits.

The earlier failed native Thonny functional preflight, prior environments and original proposal are preserved. R2 uses Jedi 0.19.2/Parso 0.8.4 in both the Thonny engine clone and native clone, with actual functional evidence and package locks. Native generation retains historical SlipCover; canonical evaluation uses the separate SUT evaluator. The deliberately attempted cross-harness failure remains documented in `docs/formal-thonny-compatibility.md`.

## Remaining sealing boundary

Before paid formal generation, bind the agreed method and completed held-out decision, final statistical protocol, actual clean formal-runtime commit/file inventory, exact matrix/order, canonical campaign and fresh budget headroom into an external freeze receipt. Validate the guard-aware dispatcher against that receipt; do not simply clear draft flags. Preserve structural-NA counts, project clustering, all failures and unknown reservations. No additional user approval requirement is introduced: these are technical finalization requirements within the existing autonomous authorization.

A sealing utility review will be recorded separately when its implementation is settled. This audit establishes source/sample/matrix/evidence consistency; it does not certify an unseen sealer, establish statistical power, or infer successful formal outcomes.

## Final runtime closure: 4b67097

A separate immutable audit now targets clean formal runtime `4b6709721ebb2e0e664b85468dcd6aa9947fd286`; the earlier acf2 audit remains untouched. Evidence is `artifacts/formal-readiness-v5-seal-audit/{audit.py,results.json,runtime-verification.json}`.

The refreshed `artifacts/formal-preflight-v5-r3/preflight-index.json` passes all 32 target/runner cells and links all 480 candidate IDs. Independent rechecking again verifies the exact sample/subset/order/IDs, current source files, every linked readiness attestation and underlying evidence hash. The loaded clean runtime provenance equals the fresh preflight runtime exactly.

Git-object comparison from the original generation commit `91845ac` to `4b67097` still finds only the same three non-method files changed: canonical CoverUp replay, reporting and formal dispatch. All generation/source-selection/dependency/model-transport files remain byte-identical. The 96 previously audited capacity payloads therefore retain identical prompt-construction implementation; the additional machine record verifies that the capacity runtime differs only in non-method files.

The external sealing utility was independently reviewed together with the dispatcher: 21 focused tests passed, including immutable ledger snapshots, hash-linked evidence checks and publication of `launch.json` only after validation. This readiness closure does not execute sealing or clear draft guards. No held-out comparative outcomes were inspected, and no formal generation or API calls were performed.

The final runtime verification receipt is now available: `artifacts/verification/formal-runtime-v5-r2.json` records **353 passing tests, three optional skips, Ruff/mypy success**, including canonical and native CoverUp integration. `artifacts/formal-capacity-v5-final/results.json` directly rechecks all 96 initial requests under `4b67097`, with all 96 matching prior payloads. Their runtime exactly matches the fresh r3 preflight. `artifacts/formal-readiness-v5-seal-audit/final-verification-links.json` binds and independently checks these final receipt hashes and capacity provenance. No inference from an earlier runtime is needed for this final capacity check.
