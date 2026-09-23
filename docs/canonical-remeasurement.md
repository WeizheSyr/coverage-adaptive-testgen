# Explicit canonical-source-v2 remeasurement

This is a new derived evaluation of **completed** generation runs, not a resume,
repair of raw results, or relaxation of strict `finalize_checkpoint`. The motivating
pilot has historical flutils initial universes with 228 targets and final universes
with 230: coverage discovery inherited future-annotation compiler flags. The new
Runner must prove `details.measurement_schema == canonical-source-v2` and establish
the same original-source universe in the selected SUT interpreter for every replay.

```bash
conda run -n adaptive-testgen python scripts/remeasure-canonical.py \
  --allow-canonical-source-v2 --output artifacts/NEW-derived-directory \
  artifacts/ORIGINAL-run/checkpoint.json
```

Multiple checkpoint paths are supported, all under one frozen evaluator provenance.
Each new output is OUTPUT/run_id; an existing run output is refused. Keep outputs
outside original run directories and preserve original generation artifacts. No
API, broker, budget ledger, or generation checkpoint is opened for writing.

## Verification contract

1. Require a checksum-valid completed checkpoint and byte-identified result file
   whose contents equal the committed result. Validate generation run/config/hash
   identity and preserve original fingerprints. Incomplete runs are rejected,
   including unfinished provider failures; completed prompt-rejected results work.
2. Confirm all original source hashes and selected interpreter environment match
   recorded fingerprints, both before and after replay. Record current evaluator
   provenance separately and reject changes while the batch executes.
3. Replay the common initial suite, including an empty no-tests suite. The historical
   initial and final universes must each be subsets of the canonical universe;
   migration may add targets but never remove them. Initial covered targets must
   match exactly, not only on the historical intersection.
4. Reconstruct the committed suite in original acceptance order. Independently
   replay every accepted prefix with configured stability repeats, requiring a
   constant canonical universe, positive new coverage and no regression. Reject
   duplicate accepted filenames, missing code or any suite reconstruction mismatch.
5. Replay the final whole accepted suite afresh; require it to equal the last verified
   prefix. Preserve original stop reason, generation wall time, contexts and every
   candidate record. No alternative generation or stopping trajectory is invented.
6. Recheck hashes of every file under the original run, source/environment identity,
   and evaluator provenance before writing the new result. Output metadata includes
   all original file hashes and explicit initial/final universe and coverage deltas.

An admission that no longer adds stable coverage blocks this migration. It requires
manual investigation or a separately defined evaluation, not silent relabeling.
The historical decisions were made using the historical denominator; a successful
replay proves their accepted prefixes still gain under canonical measurement, not
that generation would make identical choices had canonical measurement existed.

## Output and report boundary

`result.json` preserves the original run_id, config, generator fingerprint, candidates,
contexts, generation timings and stop events. Canonical initial/final coverage and
fresh final execution support final-coverage reporting with the existing strict
report builder. `original_generation_measurement` retains the old initial/final
coverage, validity and final execution. `evaluation_provenance` records the current
measurement schema, evaluator, environment, artifact references and elapsed replay
time separately. `accepted_suite.json` copies only the committed suite.

`candidate_trajectory_compatible=false` explicitly prohibits treating historical
candidate coverage_after/gain fields as a canonical generation trajectory.
`replayed_accepted_trajectory` separately contains canonical accepted-prefix
executions and gains. It omits rejected candidates: historical candidate validity
statistics remain original-generation execution outcomes, not new canonical
candidate measurements. Existing report code accepts the final metrics but does
not itself enforce this trajectory label; downstream plotting must use the new
explicit accepted-prefix field or decline trajectory comparison.

Costs still join the unchanged run ID to the original read-only campaign records.
This migration costs execution time but zero API calls and zero ledger writes.
Do not combine old and migrated results for the same run in one report; duplicate
run ID protection will reject that. Recompute all comparison arms under the same
new schema, rather than migrating only whichever method looks better.

Scoped tests cover source artifact immutability, prefix replay, report compatibility,
overwrite refusal, changed initial coverage, denominator contraction, lost admission,
missing measurement provenance and result tampering. The opt-in real annotation
fixture runs with `RUN_CANONICAL_INTEGRATION=1` under host Bubblewrap and requires
the finalized canonical Runner. It deliberately creates a historical smaller initial
universe and checks explicit migration without model calls.
