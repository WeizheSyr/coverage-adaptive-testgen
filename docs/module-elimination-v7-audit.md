# Independent V7 final audit

V7 fails the predeclared input and source gates. Its six-module coverage macro
passes the declared tolerance, but Black has a substantial adverse coverage
result. Do not present this development batch as successful validation.

All120planned IDs completed, with frozen generator
`adca60159f4ee09ad493f8dac06b46e248d7fc25`. The independent audit validates
checkpoint/result equality,123report provenance hashes,791exact bidirectional
request/ledger joins, and unchanged original-source canonical universes. Three
requests have unknown usage: two full and one legacy. Their original payload
bounds and2048output reservations were verified, and no pending requests remain.

## Complete outcomes, including invalid replay

There are119valid results:118passed final stable suites and one valid empty suite.
One CFG/Ansible result, `8031284e1bd5d9891c72e4eb`, is invalid after final replay.
Both replay executions passed their assertions but covered93versus94targets;
the sole coverage difference is original branch38→36. Runner correctly labels
the suite unstable and clears final covered targets. The universe is unchanged;
this is a legitimate invalid execution result, not denominator drift.

The invalid result remains in the120population. Its coverage is unavailable for
strict aggregate reporting, not silently imputed or dropped; the full-versus-
adaptive primary comparison contains no invalid final. The original automatic
audit stopped because its inherited assertion required every result to be valid.
That failed log is preserved. R2 also exposed an inherited assumption that every
coverage number was numeric; R3 explicitly retains NA and validates invalid
results. These audit corrections do not alter experiment outcomes.

All406admitted files match checkpoint and accepted-suite bytes:207whole candidates
and199passing-test subsets. Each subset reproduces the original structured-report
selection, passes separately, and gains coverage only through stable whole-suite
replay. Raw failures remain failures. Final invalidation is distinct from an
earlier successful admission.

## Gates and adverse modules

- Primary equal-module adaptive/full input ratio:1.09497075known-only,
  conservative interval[1.07662565,1.09497075]. **Fails** for every admissible
  unknown-input allocation.
- Pooled secondary:589115adaptive known input versus488616full,208versus207
  requests; full unknown input bound5681. Ratio interval[1.19182394,1.20568094].
- Coverage macro differences:−3.47366percentagepoints line and−1.67563branch.
  Both pass the prospective−5point macro tolerance.
- Adaptive/controlled-legacy input interval:[1.10621965,1.12075127], unfavorable.
- Postgain source reduction:9.40194%context-instance weighted, below10%.
  Unique-state reduction9.22798%; request-weighted9.51777%; all fail10%.

| Module | Known adaptive/full input | Line difference, pp | Branch difference, pp |
|---|---:|---:|---:|
| PySnooper | 1.33632 | −2.3333 | −1.6667 |
| Ansible | 1.20134 | −3.6585 | 0 |
| Black | 1.36871 | −15.8824 | −8.3871 |
| codetiming | 0.70006 | 0 | 0 |
| flutils | 1.08707 | 0 | 0 |
| validation | 0.87634 | +1.0323 | 0 |

Known ratios in this table do not replace unknown-usage bounds. Macro passage
must not hide Black's15.88point line and8.39point branch losses. All six projects
were previously exposed, so this remains development evidence. Controlled legacy
is the disclosed shared-harness adaptation; archived39→13trends are not matched
states or directly reproduced generation outcomes.

## Actual source elimination and anchor exposure

There are453actually sent contexts. Adaptive contributes109contexts/208requests;
its incomplete postgain subset contains79contexts/174requests. All33shorter
adaptive views delete original statement heads; none is merely formatting-only.
Postgain deletion is102/1355head occurrences, or203/3636request-weighted. Including
initial source gives102/4335heads, or203/7040request-weighted.

Every saved compact_v3 anchor map was checked against exact original physical
lines and its independently reconstructed missing-target snapshot, including
positive branch endpoints. Actual payloads match reconstructed saved prompts.
Selected source bytes match the frozen context reconstruction and AST origins;
source criteria and positive destinations remain represented.

Deduplicating statement origins across source plus anchors leaves102postgain
adaptive heads deleted. A conservative multiline sensitivity maps anchor lines to
the smallest containing original statement; this also leaves102deleted. Thus
anchors restore no additional deleted heads in this batch. This does not make
anchors token-free: common-prompt ratio is0.97415524context-weighted and0.97330137
request-weighted, and all payload/input costs include their text. AST formatting
also contributes to source-token savings; do not attribute every saved token to
statement deletion. Own-trajectory legacy deletion249/1382heads and CFG29/1400
are descriptive different-state counts, not matched-state causal comparisons.

## Scheduling and recovery provenance

The batch began serially. At the user's explicit request it switched to four
concurrent cases, preserving the same config, run IDs, output and frozen method.
A later external FIFO token-admission launcher addressed weighted-limiter
starvation while retaining concurrency4 and the same frozen generator source.
These are recorded scheduling deviations, not an unchanged serial protocol.

Both transition snapshots record zero pending requests. The independent audit
checks transition/receipt hashes and confirms all12completed results before the
first transition and all40before the FIFO transition remain byte-identical. The
receipts record old-process exit and released locks. Five active checkpoints
across the transitions identify potentially resumed runs; their wall times
include interruption effects. FIFO receipt records97.08seconds cooldown and a
separately hashed launcher. No inference of serial-time comparability or causal
speedup is justified. Schedule/queue changes can affect wall budgets and timing;
this batch must not be relabelled fresh confirmation.

## Reproduction

`artifacts/module-elimination-v7-independent-audit/audit_r3.py` and
`verification-r3.txt` contain the completed checks. `anchor-exposure-r3.json`
contains per-context source/anchor union counts. `final-provenance.json` links
audited files and both transition receipts. Original automatic reports and failed
audit logs remain untouched. The audit used frozenV7 PYTHONPATH, performed no API
calls and did not regenerate or reexecute candidates.
