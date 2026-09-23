# Runtime fault-injection review

Reviewed on 2026-09-23 using the `adaptive-testgen` Conda interpreter. Review ownership
is limited to `tests/test_fault_recovery.py` and this document; implementation fixes
belong to the coordinating agent. All HTTP responses use `httpx.MockTransport`;
no paid API requests occur. Engine tests use the actual Bubblewrap runner.

## Findings reproduced and resolved

Final verification: **15 passed in 6.29 seconds**, with Ruff passing. All findings below
are closed by coordinator source fixes and passing regressions. The initial run was
**5 failed, 8 passed in 4.36 seconds**; failure history is retained as review evidence.

1. **High: cancellation violates execution concurrency.** Cancelling
   `GenerationRun.execute()` releases its semaphore while its `asyncio.to_thread`
   worker remains alive. A subsequent execution with a one-slot semaphore reaches
   two active workers. Cancellation must retain ownership until the worker is stopped
   or finishes; the run lock must not release while background execution remains.
   Regression: `test_cancellation_does_not_release_execution_slot_while_worker_alive`.

2. **High: invalid usage can corrupt budget accounting or block recovery.** Negative
   token counts settle successfully; cached tokens greater than total input are also
   accepted. A string token count is persisted as usage, then makes `recover()` fail
   repeatedly. Validate integer/nonnegative counts and containment constraints before
   settlement and on recovery. Keep malformed responses as raw audit data and preserve
   unknown spending instead of creating budget credit or preventing other recovery.
   Regression: `test_invalid_usage_cannot_create_budget_credit` (three cases).

3. **Medium: a recoverable received response is sent again.** A crash immediately after
   the durable `received_usage_unverified` write leaves a complete raw response with
   valid usage, but no separate normalized `usage` field. Recovery ignores this record,
   and `generate()` issues another HTTP request for the same operation. Validate and
   normalize the persisted raw usage before deciding whether a new request is needed.
   Unknown network delivery remains distinct from a locally durable response.
   Regression: `test_durable_received_response_never_requires_second_http` (earliest
   durable-response boundary fails; later received/completed boundaries pass).

## Verified protections

- A real child process is killed immediately before atomic checkpoint replacement.
  The old checkpoint remains valid; its lock becomes acquirable; subsequent saving
  succeeds. An incomplete temporary checkpoint does not replace committed state.
- Received/completed response recovery is settlement-idempotent at later boundaries.
- A crash after pending reservation but before HTTP submission conservatively retains
  unknown reservation. Recovery may charge a second reservation; it never pretends
  to know that the earlier request could not have been transmitted.
- HTTP cancellation retains unknown spending and does not leak the API-key canary.
- A crash after candidate acceptance but before checkpoint commit re-executes the saved
  response without a new model request, duplicate suite entry or duplicate settlement.
  The test also covers a crash immediately after commit and before event publication.
- A failed final whole-suite replay marks the run invalid and clears reported coverage.
- A candidate attempting to rewrite the original imported source fails under Bubblewrap;
  the source hash/content remains unchanged and no coverage is accepted.

Run checks with:

```bash
conda run -n adaptive-testgen python -m pytest tests/test_fault_recovery.py -q
```

Tests that spawn Bubblewrap need host namespace permission. Do not substitute the
unsafe trusted-process backend or mark the fault tests xfail merely to pass the gate.
The cancellation test uses a controlled blocking runner to measure actual worker
concurrency; the checkpoint crash uses a real subprocess kill. These are complementary
fault boundaries, not a claim of protection against all power-loss/storage failures.

## Follow-up review

The coordinator added validated `Usage`, shared raw-response usage decoding, recovery
of the earliest durable-response state, and shielded execution-thread draining.
The original five failures now pass. Follow-up run: **14 passed, 1 failed in 6.10 s**.
An added drain edge exposes that a worker exception during cancellation draining
replaces `CancelledError`. The semaphore is now retained correctly, but cancellation
must remain the externally observed outcome even when the finishing worker fails.
The cancellation regression is parameterized for successful and failing workers.

## Final closure

After preserving cancellation when a draining worker raises, the full scoped suite
passes: **15 passed in 6.29 seconds**. Reviewed changes are in `schema.Usage`,
`generation.models.decode_usage`/response recovery and `GenerationRun._thread`.
No known failing regression remains in this review scope. No paid API calls occurred.
This verifies the injected boundaries listed above, not unrestricted correctness
under every operating-system failure or asynchronous shutdown pattern.
