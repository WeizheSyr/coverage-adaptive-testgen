# Pure evaluation and reporting

Run with the project Conda interpreter:

```bash
python scripts/report-results.py artifacts/run-a/result.json artifacts/run-b/result.json \
  --ledger artifacts/budget.json --audit-dir artifacts/requests \
  --output artifacts/reports/report-v1 --seed 2026 --plots
```

`build_report(result_paths, ledger_paths=(), audit_dirs=(), expected_hashes=None,
seed=0, bootstrap_samples=2000)` reads immutable artifacts. `write_report` exports
JSON, CSV, Markdown table and optional matplotlib PNG/PDF endpoint plots. Existing
report files are never overwritten. Matplotlib is optional; without it omit --plots.

Each source result gets a file SHA-256. Optional expected hashes must match every
input. An adjacent checkpoint, if present, must validate its checksum/schema and
contain an identical completed result. Config fingerprints, coverage set invariants,
initial/final denominator consistency and final execution evidence are verified.
File hashes detect changes; without external expected hashes they do not establish
independent authenticity or reproduce experiments.

Main coverage comes only from valid final suite replay. Invalid suites are explicit
NA with reason; zero branch/line denominators are separate NA. Initial, final and
newly covered target counts/rates remain distinct. Macro weights independent run
results equally; micro sums covered/total across those runs (repeats each contribute
their denominator). Both expose included/excluded counts. No missing-value imputation,
other-method substitution, best-of-repeat selection or failed-candidate coverage.

Candidate execution validity is passed candidates / all candidate attempts, including
format failures in the denominator. Test-case pass fraction is separately labeled
and pools collected test cases across attempts; these attempts are not independent
statistical samples. Formatting repair, runtime repair, initial session attempt and
passing/no-gain refinement stages are inferred from previous candidate outcomes
within the same session. This is auditable stage accounting, not a claim to identify
unique semantic test cases across regeneration. Skip/xfail outcomes do not count as
passed candidates. Candidate outcome histograms remain available in full.

Comparison cells preserve model/config/protocol identity. Variants are strategy,
history, dependencies and optional compression. Pairs require the same project,
file, qualified target, repeat and budget, and identical source/environment/initial
coverage/universe fingerprints. Duplicate run IDs and duplicate same-variant task
identities are rejected. Conflicting paired inputs raise rather than silently merge.
Unmatched and invalid pairs are reported. A repeat ID labels an independent run only
when the experiment launcher actually starts from the frozen common initial suite;
reporting cannot prove independence solely from the ID.

Paired differences are right minus left. Primary paired estimator averages all
matched task/repeat differences within each project, then weights projects equally.
A seeded percentile bootstrap resamples whole project means, preserving within-project
clustering and avoiding candidate-level pseudo-replication. Fewer than two projects
means no CI. Also report run-weighted difference explicitly; it need not equal the
project-weighted estimate. This simple cluster bootstrap does not estimate new-project
generality from a single project and does not replace sufficient independent repeats.

Cost joins every ledger/audit request by run_id, including tool continuations,
summary calls and retry attempts. Ledger signatures and completed usage-to-price
arithmetic are checked. Actual settled USD and unknown/pending reserved USD remain
separate; missing ledgers mean NA, never zero. Audit-only records report available
usage but cannot invent prices/reservations. Price snapshots and source paths are
recorded. Unknown requests retain reservations; these are not actual billed charges.
Candidate-only usage is never substituted for complete call accounting.

Plots show final independent-run coverage versus total settled API USD or wall time.
Unknown-cost runs are excluded from the cost panel, retained in JSON. These are
endpoint scatter plots, not invented within-run coverage trajectories. Local compressor
compute cost is outside API USD unless separately reported by the caller; compressor
wall time is included in measured run wall time according to its loading protocol.
Report recommendations only flag observed invalidity, missing accounting, pending
requests and insufficient repeats/projects. No pilot improvement or production-readiness
claim is inferred merely because files exist.
