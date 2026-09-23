# Historical CoverUp algorithm with transport and sandbox adaptation

This track executes upstream CoverUp 0.6.1 at commit
`130238ebedff38c7671a4a7d47fbea942f13b527`, associated with the official evaluation
checkout `f3173196b90181974b0b684600ffde42ac36672c`. It is an **adapted upstream
algorithm**, not an exact reproduction of historical GPT-4o results and not the
shared-harness CoverUp-inspired baseline. Historical source is archived unchanged;
its installed Python files are checked against the archive receipt before runs.

The native segmentation, prompts (`gpt-v2`), static `get_info` tool, coverage
feedback, candidate validation and acceptance loop remain upstream code. Each
pass uses three attempts, five test repetitions and historical pytest-cleanslate
isolation. The default three passes accumulate the generated suite. Runtime
package installation is disabled: prepare dependencies in the isolated environment.
The compatibility Conda environment differs from the original evaluation Docker
image. Module selection and one-pass smoke runs must be recorded separately from
full three-pass evaluation.

## Adaptation boundary

A keyless upstream controller receives a dummy OpenAI token. Its request method
calls an authenticated localhost broker, which converts Chat messages and tool
calls to Responses input without changing prompt text or tool results. The broker
uses the core model and canonical campaign ledger; provider credentials stay in
the trusted broker. Function schemas retain non-strict upstream semantics.
Terminal provider/budget errors stop the worker, rather than triggering upstream
unbounded transport retries. Native request/response records are in transport.json;
core API logs and the shared ledger are authoritative for actual/reserved costs.

Only upstream test subprocess dispatch is replaced. Its original SlipCover and
pytest command executes in fail-closed Bubblewrap with no network, isolated PID
namespace, a minimal environment, read-only prepared project and test mounts,
and one writable coverage-output file. It cannot see the broker token file or
host credentials. OS limits bound native execution memory, CPU, file size and
file descriptors. The source project must be a prepared public benchmark tree,
not a working directory containing private files; the whole project is visible
to its own tests. Symlinks are rejected. Output must be outside that project.
Source hashes are checked again after execution. No unsandboxed fallback exists.

`run_coverup(CoverUpConfig(...), model, output)` preserves native acceptance and
returns `adaptation-result.json`, native logs/checkpoints/coverage, transport logs,
environment versions and source hashes. A shared Runner can separately remeasure
the final suite on the common coverage universe; it never decides native candidate
acceptance. Do not feed these native artifacts directly to the method result.json
aggregator without an explicit conversion and separate final measurement.

Per-run USD/call/token limits are registered on the same canonical ledger before
starting the broker. `timeout` bounds the entire independent run across passes.
Timeout/cancellation kills and drains the worker process group; broker shutdown
cancels pending model tasks. Unknown in-flight provider reservations remain governed
by core accounting. Checkpoints are preserved, but this adapter currently starts a
new run rather than offering cross-process resume.

## Running

Use an explicit core interpreter and an isolated CoverUp interpreter. The CLI's
`--live` path requires the main repository's **absolute** campaign path, including
when launched from a frozen generator worktree. Never construct another paid ledger.

```bash
/root/miniconda3/envs/adaptive-testgen/bin/python -m adaptive_testgen.baselines.coverup \
  --project-root /absolute/prepared/project \
  --source-dir /absolute/prepared/project/package \
  --module-file package/module.py \
  --python /root/miniconda3/envs/adaptive-coverup/bin/python \
  --source-receipt /root/SANER-2027/coverage-adaptive-testgen/artifacts/baselines/coverup-historical/source-receipt.json \
  --output /absolute/new/run-directory \
  --passes 1 --wall-seconds 120 --max-usd .05 --max-calls 6 --max-tokens 60000 \
  --live --campaign /root/SANER-2027/coverage-adaptive-testgen/configs/campaign.json
```

For no-API testing, replace `--live --campaign ...` with `--replay replies.json`
(a JSON list of model reply strings). Native integration tests additionally exercise
real get_info tool calls using an in-memory ReplayModel. The JSON under configs/
records the protocol; the CLI consumes explicit arguments, not that JSON directly.

## Verification and limits

Offline V5: seven adapter/integration tests passed in 4.51 seconds (root host
execution). They exercised real historical upstream native acceptance, tool round
trips, no host key/file/network access, terminal budget refusal, and broker task
cancellation. These are no-paid-call tests. Reconstructed environments have identical
61 distribution versions and all 17 upstream Python source hashes; proof is in
`artifacts/baselines/coverup-historical/rebuild-proof.json`. Installation receipts
and source archive are retained under that directory. Rebuild instructions and
exact locks are in `env-locks/coverup/README.md`.

These fixtures do not establish dataset-scale validity or claim a historical
coverage result. Project-specific dependencies, original package layout and final
independent suite measurement still need validation for each benchmark.

The first project pilot exposed a transport edge case: LiteLLM serializes normal
assistant replies with `tool_calls: null`. Native error-repair history now preserves
those replies and treats null as no tool calls. All seven requests recovered from
that pilot's native log convert offline, including the failing repair request;
all retained temperature 0.0. Broker failures are now recorded before validation
or conversion, with `failure_stage`/`error_type`, and the result exposes a
`worker_stop_cause` pointing to its transport request index. This fix changes no
prompt or decoding setting. A native failing-test-to-repair integration fixture
covers the previously missing path.

For integration tests in clean/frozen worktrees, set `COVERUP_TEST_RECEIPT` to the
absolute prepared source-receipt.json in the main checkout. The test fixture checks
this prerequisite explicitly; ordinary tests skip the integration suite unless
`RUN_COVERUP_INTEGRATION=1`. V7 host validation passed all 10 tests in 7.01 seconds;
the prior seven-test suite also passed in the reconstructed environment.

Each logical broker request has a distinct sequential purpose in core accounting.
Thus an identical uncovered-segment prompt in a later native pass receives a fresh
model request rather than the core crash-recovery cache response. Transport retries
within that request retain its operation identity; all requests share the same run
ID and canonical per-run budget. The adapter refuses existing output directories,
so the sequence requires no cross-process resume recovery. The three native passes
accumulate one suite and are not independent experimental repeats. An offline HTTP
mock verifies two identical native prompts yield two calls under one run budget.
