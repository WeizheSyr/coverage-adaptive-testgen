# Method, state and result contract — schema version 1

`schema.py` defines original-file Target(path,line,end?), Coverage(universe,covered),
ExecutionResult, ContextView, Usage and ModelReply. A branch uses SlipCover's
reported source/destination pair; it is not an arbitrary CFG edge. Coverage
percentages with an empty denominator are null, not fabricated 100%.

`RunConfig` is the serialized method contract. Full/CFG/dependency context,
retain/reset history and prefetch/demand/hybrid dependencies are independent axes.
The primary initial strategy uses CFG + reset + static extractive summaries;
future replacements must retain independent names and be evaluated explicitly.

Checkpoint envelopes contain schema_version, state and SHA256 of canonical state.
State contains config/run identity, source/generator/environment fingerprints,
round/session, complete accepted suite, initial/current coverage, explicit messages,
contexts, candidates, replay cursor and pending received model response. Resume
requires matching fingerprints and an exclusive advisory file lock.

A result contains the same identities, stop reason, validity, initial and final
coverage, final complete-suite replay, candidate records, context provenance,
accepted count and wall time. The final coverage comes only from a fresh successful
stable replay. JSON artifacts are evidence, not an invitation to revise source
measurements based on other methods. Full details evolve with tested implementation.

The authorized API ceiling for this implementation and verification is $200 using
GPT-6 Luna (user reply, 2026-09-23). A persistent shared ledger must be used for all
paid implementation runs. This ceiling is not authorization to launch a separately
scoped full benchmark. Paid fixture smoke and project pilot/extension work have
occurred under this ledger; consult durable request audits and finalized reports
for actual costs and completion rather than inferring them from configuration.
The proposed formal matrix remains unexecuted and requires separate authorization.


Reporting joins each run's own measurements and request accounting. A registered
run with zero requests has evidenced zero API cost; missing accounting remains
unknown. Expected matrices and scheduler snapshots expose missing/failed tasks
without inventing coverage rows. Independent repeats retain distinct identities;
repeat SD is undefined with fewer than two observed repeats.

Timing provenance is explicit. New end-to-end timing includes initialization;
historical freezes retain their recorded scope. Offline-recovered wall-time
proxies may be numeric but are marked incomparable and excluded from timing
statistics/plots. Recovered coverage requires a separate successful replay with
original source/environment fingerprints and records evaluation provenance.

Formal module complexity is fixed before outcomes: complex if any manifested
method has proxy complexity >=10 or source span >=50; ordinary if methods exist
but none qualify; no_callable if none were extracted. Manifested nested/async
methods participate. Metadata labels do not alter coverage denominators.
