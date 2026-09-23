# Adaptive rendering v4: source ordering and marker overhead

2026-09-23. Offline renderer-only improvement; no paid calls, no new module selection, no graph tuning, and no changes to frozen runtime `4bc4196`.

## Change and boundary

**Measurement rule:** `proposal_used` means a shorter source view passed the local token gate; it does not by itself establish code elimination. Genuine statement-head deletion requires a separately measured positive difference between original and selected retained AST statement heads. A view may save tokens while retaining every statement head.

The bounded-output v3 algorithm is unchanged. Its retained original statements, guards, else separators, opaque regions, bounded output definitions/effects, support selection and strict no-expansion token gate remain in place. Metadata still records `algorithm_version=adaptive_bounded_output_v3`; `renderer_version=source_ordered_ranges_v4` identifies the rendering change.

Primary and output-evidence lines now render once, in original source order. Each contiguous block has one compact `# Lfirst-last` marker. Gaps between ranges already identify omissions; redundant `# omitted` markers are removed. The separate appended output section and its repeated explanation are removed. `output_evidence_lines`, closure provenance and semantic limitations remain in metadata. The system prompt already says these are incomplete, prompt-only original-source excerpts, not executable replacement code. A fully retained source scope still has no marker overhead.

Copied code lines are unchanged; line maps preserve original coordinates and use null only for generated markers. No source line is duplicated. This does not improve the graph's pruning proposal: it can make an existing smaller proposal pass the unchanged strict token-saving gate more often. Formatting savings and newly selected genuine statement deletion are reported separately.

## Verification

62 tests passed in 0.38 seconds (44 adaptive fixtures plus 18 existing context fixtures). Ruff and mypy passed for the owned module/tests. New regressions verify source ordering when output evidence precedes another primary statement, exact maps, no duplicate code, preserved criteria/output metadata, one marker per block, and a short function whose genuine deletion now passes the existing gate. Its v3 proposal was 37/37 source tokens and therefore rejected; v4 is 30/37 and selects the unchanged reduced statement set. Existing no-expansion/full-fallback tests still pass.

## Fixed historical comparison

Input: `artifacts/reports/module-elimination-dev-v3/sent-contexts/audit.json`. Only its 142 `sent_exact` contexts are included; no new contexts or samples are selected. Recorded checkpoint and original-source hashes were verified before reconstructing each context. The comparison loads frozen `artifacts/worktrees/elimination-dev-v3/src/adaptive_testgen/context/adaptive.py` directly as the v3 implementation and current main as v4.

For **every** context, v3 and v4 proposal retained lines, retained statement heads, output-definition/effect lines, output-evidence lines and support retained lines were asserted identical. Every selected original criterion remains retained. Local token counts use `o200k_base`. Active-user prompt counts replace only the source-view section in the same historical context, preserving targets, shared support and dependency text. They are not full serialized API input usage and do not measure retained conversation history or backend token accounting.

| Fixed population | Contexts | Selected shorter views v3 → v4 | Selected deleted statement heads v3 → v4 / original | Source tokens v3 → v4 | Active-user prompt tokens v3 → v4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| All sent contexts | 142 | 20 → 55 | 426 → 509 / 8,582 | 192,041 → 190,023 | 354,517 → 352,499 |
| Distinct module/callable/remaining-target states | 18 | 4 → 9 | 66 → 74 / 611 | 13,827 → 13,469 | 28,943 → 28,585 |
| Context index after initial context | 82 | 20 → 55 | 426 → 509 / 1,462 | 31,081 → 29,063 | 87,857 → 85,839 |

All selected source and active-user prompt counts are non-increasing. Across all sent contexts, local source tokens fall 1.05% and active-user prompt tokens 0.57%. After the initial context, these reductions are 6.49% and 2.30%. The repeated sent-context rows are exposure-weighted observations, not independent samples; distinct-state results provide the separate deduplicated view. “After initial” is an index-based stratum, not a new claim that every intervening response gained coverage.

The hypothesis is supported as a modest efficiency improvement: lower marker overhead makes more existing proposals pass the token gate. Statement deletion must be checked independently for every selected view; the fixed historical audit below confirms it for these particular selected views. It does not establish better generation coverage or model quality, and the whole-context savings remain small. No paid v4 pilot has been run by this task.

Evidence SHA256:

- Historical audit: `b73bde493d539d0a088d36e4c99ca129b561c0898ec520aab688682e80e591a6`.
- Frozen v3 adaptive module: `0b35cbee867b8f122629c4d523ef3dd116e6d1db416c81763f641e296306e0c1`.
- Compared v4 adaptive module: `a6e168b3f457cbe8aa53c4b2e05460bd49b1567a2f945c20cb4eba82a64fe54b`.

Only `context/adaptive.py`, `tests/test_adaptive_context.py` and this document are changed by this task. Root owns integration, final freeze and any decision to run a paid pilot.


## Independent classification correction

The later fixed-first-test warm-start preflight exposed a necessary distinction: its next selected `is_palindrome` view used 357 source tokens versus 395 for full text while retaining all 16 statement heads. That is a shorter selected view, **not genuine statement-head elimination**. It is a separate state and is not silently added to the fixed 142-context historical population above.

A new reproducible audit loads frozen v3 (`4bc4196`) and frozen v4 (`20bbfb6`) independently, rechecks source/checkpoint hashes, proposal code-selection invariants, selected original-line mappings and criterion retention, and classifies every selected view by actual deleted statement heads. The original numeric totals above remain correct; the gate flag alone was insufficient evidence for interpreting them.

| Classification | All 142 contexts: v3 | All 142 contexts: v4 | 18 distinct states: v3 | 18 distinct states: v4 |
| --- | ---: | ---: | ---: | ---: |
| Shorter proposal selected | 20 | 55 | 4 | 9 |
| Selected with positive statement-head deletion | 20 | 55 | 4 | 9 |
| Selected with zero head deletion and no omitted significant code tokens | 0 | 0 | 0 | 0 |
| Selected with zero head deletion but other code-token omission | 0 | 0 | 0 | 0 |
| Full reference selected | 122 | 87 | 14 | 9 |

Thus all 55 shorter selected v4 views in **this particular historical population** also have positive statement-head deletion, established independently from retained coordinates. This does not make `proposal_used` a valid proxy in other states. The new warm-start counterexample demonstrates why the two indicators must remain separate in future reporting.

For the historical zero-head/format-comment-only subgroup, there are zero rows and therefore zero source/prompt token deltas to attribute. The audit identifies that subgroup only when all original statement heads remain and tokenizing the original source finds no omitted significant tokens (comments, whitespace and indentation tokens excluded). If a zero-head view removes other significant tokens, it is reported separately rather than automatically called formatting-only.

The historical total 2,018-token active-user reduction is a whole-string comparison across all views. It must not be interpreted as an additive split into “format savings” and “statement-removal savings”: BPE boundaries, marker changes and gate decisions interact. Even views with genuine head deletion receive renderer savings as well.

Reproducibility artifacts: [audit.py](../artifacts/adaptive-rendering-v4-audit/audit.py), [rows.json](../artifacts/adaptive-rendering-v4-audit/rows.json), and [summary.json](../artifacts/adaptive-rendering-v4-audit/summary.json). Rows preserve per-version proposed/selected original-line and statement-head sets, omitted significant-token counts, category, source hashes and local token measurements. This audit made zero API calls and did not alter runtime, tests, frozen worktrees or live experiment artifacts.
