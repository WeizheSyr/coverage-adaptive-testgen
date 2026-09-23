# Running and recovering experiments

All Python commands run in an explicit Conda environment. Setup and platform locks
are in README.md; `scripts/check.sh` makes no paid model requests.

## Replay smoke

```bash
conda run -n adaptive-testgen adaptive-testgen run configs/offline-demo.json \
  --replay configs/offline-replies.json --output artifacts/my-replay
```

## Live campaign

`configs/campaign.json` is the explicit authorization and resolves exactly one
shared ledger relative to that file. Every primary, ablation and baseline process
must use that same campaign file. Never copy a campaign into a different worktree
and assume its relative ledger still names the original file. From a frozen
worktree pass the absolute path to the original authorized campaign manifest.

```bash
conda run -n adaptive-testgen adaptive-testgen run configs/live-smoke.json \
  --live --campaign configs/campaign.json --output artifacts/my-live-smoke
```

The current campaign authorizes gpt-6-luna and a cumulative $200 ceiling. Per-run
USD/call/token/wall limits reside in each RunConfig; they cannot enlarge the shared
campaign ceiling. Unknown HTTP outcomes retain reservations. Stored price snapshots
must match the selected model/tier; this configuration uses standard short-context
pricing and refuses a request bound above 272K input tokens.

`batch CONFIG --live --campaign ... --output ... --concurrency 2` accepts a JSON
object with `runs`, a list of complete RunConfig objects. Method runs specify
qualname; module-budget runs set qualname=null. `expand_matrix` creates independent
repeat/budget/variant configs, all with the same frozen initial suite. Duplicate
run IDs are rejected. Keep execution and model-request limits separately bounded.

## Recovery

Run the identical command with the identical output directory. It resumes the
checkpoint only if config, generator code, SUT tree and environment fingerprints
match. Complete runs rematerialize deterministic result exports without API calls.
Only one writer may own a run. Never restart into a fresh output directory to
pretend an interrupted repeat is a new independent repeat.

Pending durable responses are reused after restart. Requests without a recoverable
response remain unknown in the campaign ledger; a later retry is another accounted
attempt. This is not an exactly-once network guarantee. Checkpoints are atomic,
checksummed and keep a previous version; corrupt checkpoints fail closed rather
than silently reverting accepted tests or spending. Inspect `checkpoint.previous.json`
explicitly before any manual recovery.

A cancelled execution retains its concurrency slot until the bounded child runner
has exited and cleaned descendants. No automatic trusted-process fallback exists.

`adaptive-testgen status artifacts/RUN_ROOT` reports checkpoint progress; it does
not claim a process is alive. Check the actual process/session before restarting.

## Results

`result.json` contains final stable whole-suite metrics, separate initial coverage,
all candidate outcomes and context provenance. `accepted_suite.json` maps test
filenames to executable pytest source. `checkpoint.json` contains full messages and
pending state; `events.jsonl` is a journal, not the authoritative suite. API request
and raw response records live beside the shared campaign ledger in `api-calls/`.
No authorization headers or API keys are written there.

Use scripts/report-results.py for pure JSON/CSV/tables/plots (docs/evaluation.md).
Coverage is never accumulated from failed candidates or repaired using another
method's result. No-branch denominators are NA, with a reason.

## Freezing

Finish checks and review, commit source/config/locks, and run formal experiments
from a clean checkout or detached worktree. Save the manifest hash, config, commit
and artifact hashes. Development smoke runs record dirty state explicitly and must
not be presented as frozen research evidence. Artifact directories are ignored by
Git; preserve them and commit a small inventory with hashes, not credentials or
large generated test trees. Never overwrite previous run directories.

## Timing boundary

From the post-pilot timing fix, wall time starts when the scheduled task begins,
including environment fingerprinting, initial suite/probe, dependency prefetch and
first compression; it ends after the final stability replay. Queue waiting is not
charged. Resume downtime remains part of elapsed wall time. Budget checks stop new
rounds; in-flight requests/executions and mandatory final validation may overrun,
with `wall_overrun_seconds` reported explicitly. The frozen c5a4dba pilot predates
this fix: its wall values exclude initialization and must not be described as full
end-to-end runtime. Its API ledger still includes all paid requests.
