# Held-out v5 protocol and method lock

Declared after the complete v5 development results and before any held-out model
request. Generation method is locked to commit
`91845ac215a7386b149fd6eae1f3b4e221281620` in
`artifacts/worktrees/elimination-dev-v5`. This includes the shared wildcard and
assignment-evidence correction, v4 source renderer, unchanged adaptive selection,
controlled legacy_backward, and canonical-source-v2 evaluation. No method or
prompt tuning will use these held-out outcomes while retaining a confirmation
label. A subsequent redesign would explicitly consume this set as development
and require separate validation. The formal sample excludes all six development
and held-out projects.

The source-only selection remains exactly
`configs/module-elimination-heldout-selection-v2.json`: ansible.utils.jsonrpc,
blib2to3.pgen2.parse and pysnooper.utils. All are CM; this validation does not
establish PY generalization. No substitutions or outcome-dependent seed choices.
The earlier v2/v3 planning matrices remain preserved and unlaunched.

`configs/module-elimination-heldout-v5.json` contains 60 cells: three modules,
four arms (full/cfg/legacy_backward/adaptive), five independent repeats. All use
reset history, shared_full support, prefetch dependencies and empty initial suites.
Per-run budgets: 20 rounds, 5 stagnant rounds, 28 HTTP calls, 250000 tokens,
USD0.25, 1800 seconds. Same gpt-6-luna with reasoning none, initial temperature0,
format-repair temperature0.7/top_p0.95, maximum output2048. All attempts, unknown
usage, refusals, invalid candidates and zero-gain runs remain in the analysis.
The canonical campaign remains the main repository's absolute
`configs/campaign.json`, USD200/10000 calls/100M tokens; do not copy its ledger.

Execution is serial (concurrency1). Deterministic order groups module/repeat by
SHA256("heldout-v5:"+target_file+":"+repeat), with within-block method order by
SHA256(the same string+":"+strategy). Freeze the exact matrix hash before launch.
Recovery uses the same frozen source and existing run IDs/checkpoints; completed
runs are not selectively replaced. Preserve infrastructure failure evidence.

## Preflight and decision rule

Frozen91845ac passed280 tests with7 optional skips, Ruff and mypy. Fresh canonical
empty/import-only execution passes6/6 with exact original source and unchanged
universes98/133/84. Initial prompts pass12/12 capacity checks, with four identical
arm payloads in each module. Evidence: `docs/heldout-v5-preflight.md` and
`artifacts/heldout-v5-preflight/`. Neither check generated held-out tests.

Use the same declared v5 engineering gates: module-macro ratios of arm mean total
provider input, adaptive/full upper unknown-usage bound below1; module-macro
line and branch adaptive-minus-full differences at least-5 percentage points;
and at least10% source-token reduction on adaptive's own actually sent incomplete
post-gain contexts, using module-macro ratios of token sums. Unresolved usage or
coverage evidence prevents a conclusive gate. If no modules have source
opportunities, the source gate is not established rather than automatically
passing. These are a small held-out engineering validation, not a powered formal
noninferiority test. All three modules remain in total-input and coverage analyses.

Report original-statement deletion separately from format/comment-only shortening.
Include context-instance, unique-state and request-weighted sensitivities, matched
same-state full/legacy reconstruction, opportunity counts and all-module zero-saving
sensitivity. Full serialized-request source-only replacements are counterfactuals,
not observed alternative trajectories. Known provider input/output/cost and unknown
reservations are separate. Controlled legacy comparison is secondary, preserving
per-module reversals; it cannot replace the primary full baseline.

A favorable result allows proceeding with the method's formal protocol. An
unfavorable or unresolved result is retained and described; it cannot justify
changing thresholds, modules or calling another tuned run untouched confirmation.
Original paper numbers remain trend references, never acceptance targets.
