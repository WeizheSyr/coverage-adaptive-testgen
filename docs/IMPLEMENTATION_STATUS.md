# Requirements and evidence

Intermediate integration status, 2026-09-23. The last previously verified pilot
freeze is `c5a4dba` (114 tests, Ruff/mypy clean). Further reporting, timing,
recovery and baseline changes are being integrated; that count does not certify
the current working tree. Root final verification and artifact audit are pending.

| Gate | Implemented or verified evidence | Remaining acceptance evidence |
|---|---|---|
| M0 | Independent Git/package; Linux Conda and pip locks; independent core reconstruction; schemas, provenance, offline CI definition | Final integrated clean reconstruction; hosted CI observation |
| M1 | Actual Bubblewrap execution; immutable original SUT; stable line/SlipCover branch coordinates; complete-suite replay; pure reporting | Final regression freeze after current changes |
| M2 | Full/CFG/dependency contexts; static summaries; prefetch/demand/hybrid providers; coverage-triggered reset; module shared suite | Final integrated regression audit |
| M3 | Bounded scheduling; atomic locked checkpoints; fingerprinted resume; durable shared ledger; retries/rate limits and injected failures | Final timing, provider rejection and recovery regression evidence |
| M4 | Four mechanism variants; optional real offline LLMLingua2; isolated Pynguin diagnostics; historical CoverUp provenance and controlled-history implementation | Root review of upstream adaptation and live/history artifacts; retain unsupported/provider failures explicitly |
| M5 | Paid fixture smoke; preregistered 72-run, three-project primary pilot and 16-run extensions; ledger/audit artifacts retained | Final completeness/recovery reconciliation, analysis, failure cases, curves and evidence-based budget/repeat recommendation |
| M6 | Pinned 24-project/509-module sources; all environments independently rebuilt; 509 original/rebuilt import and exact coverage-universe matches; predeclared strata; full formal draft; repeat/subgroup/missing-task reports | Final operational documentation/requirement audit and clean release freeze; formal execution remains separately scoped |

## Concrete preparation and reporting artifacts

- `benchmarks/manifests/`: pinned CSVs/tree identities and compact full-source/
  verified-environment inventories. Full source receipts verify unchanged SUTs.
- `benchmarks/env-locks/full/`: 24 project lock sets, compatibility adaptations
  and independent reconstruction evidence. Python 3.11 harness adaptations are
  explicitly distinct from historical dependency pins.
- `artifacts/benchmarks/cm-py-full-v4.json`: complete source manifest.
- `artifacts/benchmarks/cm-py-environment-verified-v1.json`: frozen joined source,
  environment and module-probe evidence. Older versions and failed attempts remain.
- `artifacts/benchmarks/formal-proposed-v2.json`: 509 modules × four variants ×
  three repeats × budgets $0.01/$0.03 = 12,216 configurations, $244.32 ceiling sum.
  All configurations are planning-only, with separate authorization required.
- Reporting now supports evidenced zero-request accounting, expected task/status
  reconciliation, per-task repeat mean/sample SD, metadata subgroup labels, and
  explicit incomparable wall-time exclusion. Scoped formal/report checks: 18 pass,
  Ruff/mypy clean; these do not replace the final integrated suite.

Source preparation, environment compatibility, completed generation, and research
comparison are separate gates. Historical paper tables do not supply new results.
The $200 user authorization covers implementation/pilots, not the formal campaign.
Large local artifacts live under ignored `artifacts/`; compact inventories and
locks are versioned. Artifact paths describe this workspace; clean-machine
reconstruction follows [benchmarks](benchmarks.md), [operations](operations.md)
and the [formal protocol](formal-protocol.md).

Remaining root-owned closure includes final pilot/extension outcome accounting,
external/history review, final checks/rebuild, exact commit-to-artifact provenance,
updated memory and authorized remote synchronization. This document deliberately
remains intermediate until those results are recorded.
