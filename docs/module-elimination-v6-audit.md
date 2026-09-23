# Independent V6 development audit

V6 fails the predeclared input and source gates. Coverage passes the six-module
macro tolerance. Do not launch validation or seal a successful method decision.
All six modules were previously exposed; these120 runs are development evidence.

The audit verifies exact120 matrix IDs, all checkpoint checksums/result equality,
generator `8f8f0a414efac0f02f94f7eb85b155af86517de6`, unchanged original-source
hashes, identical initial/final canonical universes, and120 passed final stable
suites. All784 request IDs join bidirectionally with the ledger and payload audit.
Two unknown calls belong to CFG and legacy, with UTF8 payload bounds2791/2773
plus2048 output reservations. Adaptive and full have no unknown usage.

## Decisions and module reversals

The primary equal-module mean of repeat-mean input ratios is1.21631583: adaptive
uses21.63% more input than full. Pooled input is528104 versus471018 (197 versus180
requests), a secondary ratio1.12119707. Coverage macro differences are
−0.33437percentagepoints line and−0.72866points branch, within the declared−5point
margin. The controlled-legacy secondary ratio is1.16358107, with conservative
unknown bounds[1.15691050,1.16358107], also unfavorable.

| Module | Adaptive/full input | Line difference, pp | Branch difference, pp | Postgain heads deleted |
|---|---:|---:|---:|---:|
| PySnooper utils | 0.85891 | +1.6667 | +2.5000 | 0/122 |
| Ansible jsonrpc | 2.17480 | −1.9512 | 0 | 20/396 |
| Black parse | 1.15809 | −2.9412 | −8.3871 | 11/527 |
| codetiming timers | 1.32236 | 0 | 0 | 0/33 |
| flutils packages | 0.82637 | +1.2195 | +1.5152 | 52/206 |
| string-utils validation | 0.95737 | 0 | 0 | 8/156 |

Black branch coverage reverses more than the macro tolerance; macro passage must
not hide this module result. Ansible and codetiming input increase substantially.
These comparisons do not establish which simultaneous V6 intervention caused a
change from V5. Historical archived39→13 elimination is not a matched-state
baseline; controlled legacy here is the disclosed shared-harness adaptation.

## Corrected context-instance accounting

The original automatic report is preserved under
`artifacts/reports/module-elimination-dev-v6`. Its exact-content matcher marked38
requests ambiguous because two saved context instances reconstructed to the same
complete prompt bytes. This is14 omitted sent context instances:17 adaptive,
13full,6legacy and2CFG requests. All ledger request identities remain exact;
primary input/coverage conclusions are unaffected.

The independent resolver checks exact full prompt/source equality and identifies
the active instance using saved accepted-candidate completion boundaries against
ledger request start times. It additionally verifies the cumulative
`candidate.budget_after.calls` event boundaries against each request ordinal;
timestamps must be strictly ordered and cannot tie a candidate boundary. All784
requests agree, including the746 previously unique matches. This yields416sent
contexts rather than402. Evidence and conservative upstream changes remain
separate from the immutable original report.

Corrected adaptive accounting is108contexts/197requests; incomplete postgain
accounting is78contexts/165requests. All24shorter views delete original statement
heads; none is format-only. They delete91/1440postgain head occurrences,
or177/3540when weighted by requests. Including initial contexts gives91/4420
heads, or177/6704request-weighted. These counts use saved original AST origins,
exclude synthetic statements, and verify source criteria and positive branch
destinations. The reconstructed source text exactly matches all416actual views.

Corrected six-module postgain source-token ratios are0.91718633by context
occurrence,0.92246868by unique state and0.90908591by active request. The primary
source reduction is8.2814%, below10%; the original omission yielded7.5556%.
Common-user-prompt ratios are0.97539635context-weighted and0.97333712request-
weighted. These are local tokenizer counterfactuals, not actual API input savings.
AST reformatting contributes to token changes even when true head deletion is
positive; all token savings must not be attributed to removed statements.

## Candidate admission evidence

All368accepted files match `accepted_suite.json` and checkpoint suite bytes:
161whole candidates and207passing-test subsets. Every subset reproduces the
saved static selection from the original structured pytest report, executes
independently, and passes at least two stable complete-suite replays. Admitted
coverage gain equals replay gain; rejected candidates leave accepted coverage
unchanged. Raw failing outcomes and original code remain intact.

| Arm | Raw candidates | Raw passed | Whole admitted | Subsets admitted |
|---|---:|---:|---:|---:|
| full | 182 | 70 | 38 | 47 |
| adaptive | 201 | 68 | 44 | 54 |
| cfg | 212 | 73 | 40 | 53 |
| legacy_backward | 195 | 69 | 39 | 53 |

Raw execution validity and admission success are different measurements; subset
admission does not relabel a failed original candidate as passed.

## Reproduction and limitations

Independent artifacts are in `artifacts/module-elimination-v6-independent-audit`:
`audit_r2.py`, `verification-r2.txt`, `resolve_contexts.py`,
`resolved-contexts.json`, `context-resolution-verification.txt`,
`recompute_source.py`, `resolved-comparison.json`, `resolved-source-summary.json`,
`verify_resolved.py`, and `resolved-actual-verification.txt`. Run scripts from the
repository root with `PYTHONPATH=artifacts/worktrees/elimination-dev-v6/src` and
the Conda adaptive-testgen interpreter. Original stopped audit and its explanation
are preserved. No API or generated-test execution was performed by this audit.

The source audit establishes provenance and the declared retention checks; it is
not proof that a heuristic excerpt preserves every behavior needed by an LLM.
Future context matching should resolve duplicate byte matches only with complete
request inventory, strictly ordered ledger events and candidate call-count
boundaries agreeing with completion chronology; absent or tied evidence must
remain ambiguous. Unique byte matches should remain unchanged.

The tested upstream correction is now in `evaluation/context_audit.py`, with
`tests/test_context_audit_chronology.py`:18 audit/anchor tests pass, Ruff and mypy
pass. Exact unique byte matches retain their behavior. Chronology-resolved rows
retain downstream-compatible `match_status=exact_unique`, with explicit
`match_resolution=accepted_event_chronology` and original candidate indices.
Cached-response reuse may repeat a cumulative request count; completion times
still increase and all request-interval boundaries must agree. Retained histories,
missing evidence, ties, nonfinite timestamps and contradictory boundaries abstain.

The component-ready corrected audit is
`artifacts/module-elimination-v6-independent-audit/corrected-sent-contexts/audit.json`:
784 exact resolved requests,416sent contexts,72constructed-not-sent contexts,
zero missing audits and zero unknown component bytes. Earlier `resolved-audit.json`
was only an intermediate context-index correction and retains original unknown
component buckets; use the corrected-sent-contexts audit for decomposition.
Root owns generation of a separate corrected full report. `provenance.json`
hash-links the independent evidence and tested resolver files.
