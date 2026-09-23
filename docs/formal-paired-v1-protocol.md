# Formal paired v1: execution and analysis protocol

Protocol content is fixed before any formal generation. Operational sealing is
established only by a successful `seal-formal-paired.py` receipt and final
`seal.json`; this document alone does not enable execution or claim results.

## Population and comparisons

Preserve all24 source-selected modules,12 projects with2 modules each, and3
repeats. The8 auxiliary modules remain the original4CM+4PY selection from8
distinct projects. No module/repeat replacement or successful-only analysis.

The complete expected matrix is
`artifacts/formal-paired-preparation/complete-matrix-v1/expected.json`, SHA256
`83ffc759f33bbd807738197fe973b37621d38162bdb52e24ec9a982114e2b497`.
It contains648 distinct runs:576 shared-engine and72 native CoverUp;456 control
edges and72 native pairs. The original guarded expected artifact stays unchanged.

| Component | Runs |
|---|---:|
| Full / CFG / controlled legacy / Adaptive | 288 |
| Native CoverUp, all24 modules | 72 |
| Whole-module prompt_only | 72 |
| Dedicated all_remaining reset/retain, Full and Adaptive | 96 |
| Support contrast | 24 |
| Demand / hybrid dependencies | 48 |
| Static slicing / LLMLingua2 | 48 |

Full focuses the callable while preserving its body; prompt_only exposes the
original full module and retains target guidance; Adaptive reconstructs source.
The two derived contrasts Adaptive-minus-legacy and Full-minus-prompt_only use
existing matched IDs and the same project weights/indices. They add no runs,
independent samples or primary tests. All original11 control groups remain.

## Method, execution and budget

The49 generation source files must be byte-identical to the successful fresh
validation runtime `ef76822c535d2afb9361602a2d670f13cc5260a1`. The final clean
tooling commit, source inventory and all analysis/helper/test hashes are bound by
the seal. Preparatory evidence from prior commits retains its actual provenance;
source-equivalence reuse is explicit and does not claim new SUT executions.

One mixed launcher uses one shared gpt-6-luna provider, reasoning none, output
cap2048, FIFO concurrency4,60RPM and200kTPM. Native internal concurrency remains1
with3 passes. Each run has ceilings12calls/125,000tokens/USD0.15/1800seconds;
the batch ceiling is7,776calls/81Mtokens/USD97.20, not expected consumption.
Initial-payload capacity does not guarantee all12 later calls fit a run budget.

New launches use `configs/campaign-formal-paired-v1.json` and the original single
`artifacts/api-budget.json`. Administrative20,000-call/200M-token limits preserve
the originalUSD200 ceiling, prices, start/expiry, complete history and unknown
reservations. Bind and verify the migration receipt back to the original
`configs/campaign.json`; check live headroom, no pending requests and unused run
IDs immediately before launching. Never start a second provider batch or silently
resume/retry paid runs under new identities.

Generated suites execute against the original complete SUT in the existing
isolated runner. Canonical final measurement uses30-second timeout and two stable
replays. No post-hoc skip removal, invalid-as-zero, rerun-until-success or favorable
subset selection. Native generation and canonical measurement are separate
layers; original candidate counts can be NA even when accepted files are known.

## Statistical and mechanism rules

The prospectively selected rules in
[`formal-analysis-protocol-paired-draft.md`](formal-analysis-protocol-paired-draft.md)
are incorporated unchanged. Its earlier preparation-status paragraphs are
historical; actual sealing status comes from the new receipt.

Primary: all Adaptive endpoints valid, complete evidence, and both line/branch
project-equal conservative difference lower bounds strictly positive. Only the
predefined native explicit-skip category permits unknown coverage[0,1]; other
invalid or missing evidence remains unresolved. Repeats average within modules;
applicable modules average within projects; applicable projects average equally.
Structural branch-zero is NA, never0/100. Module-equal is a separate sensitivity.

Mechanism: actual sent postgain/rotation source+anchors original branch exposure
reduction>=10%, fixed24-module macro, and100% requested branch evidence retained.
No-opportunity contributes0 to that mechanism gate. Report support-union exposure
separately. Dependency/history are excluded from those source-view counts and
cannot be assumed equal across their respective treatments. Unsupported non-AST
structural mapping stays NA rather than fictitious zero deletion.

Secondary controls and the two derived contrasts report coverage, input/output/
total tokens, calls and costs with unknown-usage intervals, full invalidity and
all modules/repeats. Preserve separate batch totals and project-level estimates.
20,000 project-cluster bootstrap draws, seed20270901, PCG64; main12 projects use
the main stream, auxiliary8 use spawn_key=(1,). Preserve project order and index
hashes. This is heterogeneity sensitivity, not population significance or a new
pass threshold. No selecting favorable comparisons.

## Frozen analysis and publication boundary

`analyze-formal-paired.py` validates all648 terminal tasks, normalizes576 raw
engine endpoints, replays72 native suites, computes primary/secondary statistics,
and audits core and all576 treatment-labelled source exposure. Missing evidence
or stage failure preserves an incomplete record. Completed analysis stages do
not mean the scientific directional condition passed.

Before execution, bind the exact analysis implementation bundle, its actually
executed tests and JUnit records, full source/env/preflight evidence and this
protocol. A generation-disabled provisional seal permits check-only. Only the
final successful seal enables the launcher, which rechecks current SUT bytes,
environments, immutable evidence and live budget before constructing a provider.
Sealing, generation completion and final scientific conclusions are distinct
milestones; report them separately.
