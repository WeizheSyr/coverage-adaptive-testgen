# V7 execution amendment: four concurrent cases

User requested parallel case progress after observing serial throughput. This
amendment is prospective for remaining execution, before inspecting comparative
V7 outcomes. Preserve the original protocol and launch receipt unchanged.

Switch the single batch launcher from concurrency1 to4. Model, method/runtime
adca60159f4ee09ad493f8dac06b46e248d7fc25, exact120 IDs, sampling, per-run limits,
canonical ledger, source, and environments remain unchanged. Shared60RPM and
200000 conservative-bound TPM limiters apply across the four active cases.
Each case's feedback-dependent rounds remain sequential.

Transition at a verified zero-in-flight-request point: suspend the old parent,
inspect ledger, resume if any request is pending; otherwise send SIGINT and
continue to allow cancellation and runner cleanup. Confirm old process exited
and run locks released before resuming the SAME output with concurrency4.
Completed results are preserved; durable pending responses/checkpoints are reused.
Never run two launchers simultaneously. Archive hashes and ledger snapshot at
transition; identify completed, active/resumed, and unstarted IDs explicitly.

This is a disclosed mid-development scheduling deviation, not an unchanged
serial protocol. Preserve all120 runs and existing gates. Report scheduling phase
and any timeout/unknown usage; no wall-time method-efficiency claim from this
mixed-schedule batch. Concurrency can influence resource contention and outcomes,
so a future independent validation must declare uniform scheduling in advance.
Do not exclude resumed/serial/adverse results or replace IDs to obtain a pass.

Prerequisite: offline four-case same-project isolated execution smoke, including
timeout cleanup, original-source integrity and stable canonical measurement.
Any failure must be resolved before paid parallel execution. Host snapshot32CPUs,
31GiB RAM/~18GiB available supports an initial ceiling4, not upstream default50.
