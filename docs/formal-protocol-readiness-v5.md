# Formal protocol readiness during v5 development

Status: **not ready to launch the full formal matrix**. V5 is running from frozen `91845ac` and is not method-locked. This audit inspected specifications, source-only selection, gate handling and aggregate budget capacity; it did not inspect interim V5 comparative outcomes, held-out outcomes or make API calls.

The fixed 24-module sample and canonical preflight are concrete artifacts. The proposed 480-run experiment remains prose: there is no corresponding executable complete matrix or frozen eight-module auxiliary subset in `configs/`.

## Concrete remaining decisions

1. **Freeze the final method and held-out role.** `configs/module-elimination-heldout-v3.json` is still a 60-run `dry_run_only` plan with v3 labels and “after v3 development decision” scope. Its three preselected modules must remain fixed. A new version must bind the actual final generator/provider, evaluator and launch settings before any paid held-out run. If held-out results influence another method change, treat them as method-selection evidence; do not call them untouched confirmation. The formal 24-module sample already excludes all six development/held-out projects.
2. **Generate and validate the actual matrix.** The 480-run option comprises 288 core, 48 history, 24 native-support, 48 demand/hybrid, 48 traditional-slice/compression and 24 CoverUp runs. Those exact cells, independent repeats, immutable IDs and shared-cell references do not yet exist as a runnable config. The old `configs/formal-protocol.json` instead describes the incompatible 12,216-run/$244.32 draft and remains guarded. Do not repurpose its identity for the new sample.
3. **Freeze the auxiliary subset without outcomes.** Select the same eight modules by an explicit source-only deterministic rule, with project/suite coverage and structural-NA policy. No such selected subset is currently recorded. Do not select by reduction, baseline success or model outcome. The 24-module core already has 12 distinct projects and two modules each; auxiliary selection must preserve its own project identities.
4. **Specify each control operationally.** Fix the common runtime/model/decoding, initial suite, token/output/call/wall limits, order and canonical campaign path for all applicable arms. “12 calls/$0.15” is not enough to define traditional slicing, genuine LLMLingua, native CoverUp or Pynguin execution. Their actual adapters, model/environment locks, timeout rules and shared-budget transport need to match their named treatments. Reused reset/full cells remain the same observations, not new independent repetitions.
5. **Freeze estimands and analysis before outcomes.** The options document proposes module repeat summaries, project-equal aggregation and project-cluster intervals; the current development gate helper computes module-macro ratios. Even with two modules per project, averaging module ratios is not generally the same as taking ratios of project means. State the exact primary formula, secondary legacy comparison, uncertainty method, multiplicity family, missing/unknown accounting, and source-opportunity denominator. Decide prospectively whether 10% source/5-point coverage engineering gates are formal hypotheses or descriptive development thresholds.
6. **V5 initial-prompt capacity is now verified.** Frozen `91845ac` passed all 108 constructions (12 development plus 96 formal), with identical initial payloads across arms within each module. The largest formal total reservation is 60,917 tokens, below the proposed 125,000-token ceiling; maximum formal reservation is USD0.008382625, below USD0.15. Exact audits and reconstruction are in `artifacts/prompt-capacity-v5/` and `docs/prompt-capacity-v5.md`. Frozen source checks passed 280 tests with seven optional skips. This closes the v5 initial-capacity item, not later-request capacity, final method selection or performance. A later runtime change would require a new capacity audit; do not replace modules based on capacity or baseline outcomes.

## Source strata and structural NA

The selected sample has 12 CM and 12 PY modules, with five complex, 17 ordinary and two `no_callable` modules. After six-project exclusions, the remaining PY population has **zero complex modules** under the frozen CC≥10 or LOC≥50 rule. A balanced suite×complexity factorial interpretation is unavailable. Preserve both youtube-dl no-callable modules and anticipated fallbacks; neither is evidence of experimental failure by itself.

The updated `scripts/evaluate-elimination-gates.py` correctly distinguishes zero coverage denominators (`structural_na`) from invalid/missing observations with positive denominators. For each line/branch metric, it reports applicable and structural-NA module counts; it does not invent 100% coverage. Positive-denominator missing coverage blocks a conclusive gate, while all metrics structurally absent remain unresolved. This handles arithmetic applicability, not statistical independence or source-elimination opportunity.

Freeze an explicit formal rule for structural-NA modules in each metric and preserve their costs and validity records. `no_callable` is a source label and need not imply zero executable lines or branches. Likewise, zero post-gain elimination opportunity is distinct from zero branch denominator. Report conditional source savings and the all-module sensitivity rather than silently dropping such modules.

Twelve projects provide twelve project clusters, not 24 independent projects or 72 independent samples after repeats. Three repeats measure generation variability but do not themselves establish statistical power. No pilot-based power calculation or minimum detectable effect for this fixed sample has been established. Avoid prospective “sufficient power” claims; report uncertainty and make the inferential unit explicit.

## Current budget capacity, not an allocation

Read-only canonical ledger snapshot at **2026-09-23 10:09:54 UTC**:

- Known settled cost USD0.396118215; pending/unknown reservation USD0.044266750; available dollar headroom USD199.559615035.
- 977 of 10,000 calls consumed; approximately 4.001 million of 100 million tokens accounted; one pending request and 27 unknown records.
- About 2.576 million seconds remained within the 30-day campaign wall limit.

A second capacity-only count at **10:10:11 UTC** recorded 978 campaign calls, of which six belong to the current 60-run v5 matrix. Reserving all remaining v5 call caps gives `60×28−6 = 1,674`; the held-out plan reserves `60×28 = 1,680`; the proposed formal 480 matrix reserves `480×12 = 5,760`. Combined future worst-case demand is **9,114 calls**, versus **9,022 available: a 92-call deficit**. Unknown calls are already counted, not added again.

This does not mean actual experiments will consume every cap. It means the complete jointly reserved plan does not currently fit its call ceiling. Finish v5 and release unused planned capacity in the next calculation; if necessary revise the prospective matrix or common caps before launch. Do not increase the global limit implicitly or assume unused dollars solve the call constraint. The old options-v3 snapshot of 464 calls and 416 spare calls is stale.

At the proposed token caps, full worst-case v5 plus held-out plus 480 formal runs total 90 million tokens, below the nominal 100-million ceiling but still requiring live ledger reconciliation. Their nominal dollar ceilings total USD102, also below available dollars. Calls are the immediate binding worst-case constraint. Retries and tool requests count as HTTP attempts, and unknown reservations remain held until resolved with evidence.

## Readiness boundary

Already available: fixed source-only sample/provenance, exclusion rules, original-source canonical preflight for all 24 modules, frozen v5 initial-prompt capacity audit (108/108), 280 passing source checks with seven optional skips, and explicit structural-NA reporting.

Still required before paid held-out/formal work: final method/evaluator decision, versioned held-out specification, selected eight-module subset, actual expected 480-cell matrix and adapters, exact formal estimands/missingness rules, and refreshed worst-case budget allocation under the existing canonical campaign. None requires favorable outcomes or changing the selected projects. This document authorizes no launch and changes no configuration or budget.
