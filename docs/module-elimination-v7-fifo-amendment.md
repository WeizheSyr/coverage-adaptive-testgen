# V7 scheduling correction: FIFO token admission

After the user-requested switch to concurrency4, operational monitoring identified
one request waiting over seven minutes with no pending provider call, while other
cases progressed. Its conservative reservation weight was49574tokens. Since its
checkpoint116 smaller requests had been admitted, totaling1464455reservedtokens;
all were smaller than the waiting request. The installed aiolimiter orders waiters
by amount first. This strongly supports weighted admission starvation; no live
stack inspection was performed, so exact await location is not claimed proven.

Correct admission order using a single shared FIFO asyncio lock around existing
TPM acquire. Preserve200000conservativeTPM/60RPM, four active cases and all method,
model, sampling, data, budget and stopping settings. Feedback rounds stay sequential.
This uses an explicit external launcher whose bytes/hash/commit are recorded in
the transition receipt. The underlying generation package remains clean frozen
adca60159f4ee09ad493f8dac06b46e248d7fc25. Its generator fingerprint alone does not
identify the external scheduler; report BOTH identities. No silent monkeypatch
or relabelling of original serial/weighted schedules as FIFO.

Before paid use, verify FIFO order for mixed weights, cancellation cleanup and
shared-limiter identity without API calls. Stop current launcher at zero pending
provider requests, verify cleanup/locks, preserve existing results/checkpoints,
then resume same120 IDs/output/canonical ledger under explicit launcher. No run
replacement or removal. Record serial-completed, weighted-completed, and resumed
IDs. Historical scheduling receipts and source artifacts stay intact.

This remains a mixed-schedule development run. Waiting and restart downtime remain
in raw wall time. Do not claim wall-time method efficiency or treat scheduling
phases as randomized treatment groups. Preserve existing gates, all unknowns and
adverse cases, while reporting scheduling limitations and timeout impacts. Any
independent validation must use a uniformly declared scheduler from its start.
