# Same-state history intervention

`generation.experiments.history_interventions` prepares clean, historical-transcript
and relevant-context forks with the same original program, initial accepted suite,
coverage, method configuration and budgets. It makes no model requests.

Use a **completed retained-history** checkpoint or a separately frozen committed
snapshot. Do not read a run currently writing its checkpoint. Preparation validates
the checkpoint checksum, rejects pending responses and checks original source hashes.
When a completed run has no missing coverage, preparation selects its latest accepted
prefix whose recorded stable-suite replay still has missing targets. It reconstructs
that prefix's suite from actual accepted files and uses the corresponding prefix of
real retained messages. The selected round and source hashes are explicit. If no such
prefix exists, or reset discarded the historical messages, preparation fails instead
of making up history or running a meaningless empty-target fork. Prefix selection is
deterministic; choose experimental tasks before inspecting intervention outcomes.

```bash
conda run -n adaptive-testgen python -m adaptive_testgen.generation.experiments \
  artifacts/COMPLETED_RETAIN_RUN/checkpoint.json \
  --model gpt-6-luna --encoding o200k_base \
  --output artifacts/history-preparation/interventions.json
```

The output file must not already exist. The three `runs` entries are ordinary RunConfig
dictionaries for the campaign/GenerationRun machinery. Execute each in its own output
directory; do not share checkpoints or accepted additions between arms. For real runs,
verify each resulting `initial_coverage` equals `common_coverage` and its initial-suite
hash equals `common_suite_hash` before comparing outcomes.

## What is actually matched

Historical user/assistant text and Responses function-call/output items are preserved
as canonical JSON in one user message. This explicitly measures **transcript
augmentation**, not exact equivalence to the original native role/tool history.
The raw message items and their hash remain in the preparation artifact.

The relevant arm starts from the current selected original source, dependency summary
and remaining original coverage targets. It is token-truncated or visibly padded with
repeated `x` text to equal the historical message's **local text-token count**. Both
arms add one user message in the same position before the common current task prompt.
The clean arm adds no message and is deliberately shorter.

Tokenizer selection uses [the official tiktoken model mapping](https://github.com/openai/tiktoken/blob/main/tiktoken/model.py)
when available; otherwise an explicit encoding is required. `o200k_base` for Luna is
an explicitly recorded approximation until backend calibration succeeds, not an
assertion about an undocumented tokenizer. The tokenizer version and encoding are
recorded. On first use tiktoken may download its public vocabulary; cache it during
setup before attempting fully offline runs.

Length matching has content costs: truncation may cut code, omit relevant dependencies
or cut a target list; repetitive padding may affect attention and is not proven
semantically inert. These transformations and token counts are recorded. This control
must therefore be reported as a specific content/length intervention, not as universal
proof that history alone causes a performance difference.

## Actual API input-usage calibration

`calibrate_history_interventions(bundle, canonical_model)` is an explicitly invoked,
paid-capable helper. **Preparation never calls it automatically.** It sends the exact
paired first-step message arrays and tool definitions through `OpenAIResponsesModel`
and the existing shared `BudgetLedger`, using separate calibration run IDs and the
same run budget limits. It deliberately does not append a special “reply OK” instruction
that would change the tested prompt. Responses are still durably audited and charged.
No alternative API transport or unaccounted calibration endpoint is introduced.

Using the already-authorized cumulative ledger, the root agent can call:

```python
# model is the already-configured canonical OpenAIResponsesModel sharing the
# campaign's cumulative BudgetLedger and audit directory.
calibration = await calibrate_history_interventions(bundle, model)
atomic_json(output_directory / "input-usage-calibration.json", calibration)
```

The helper checks the actual model identity. Equality is based on nonzero actual
`usage.input_tokens` from both API responses, not estimated bytes, padding length,
output tokens or cached-token discounts. A mismatch returns
`not_equal_or_missing_usage`; it never silently relabels the pair as matched. An equal
pair is labeled `observed_pair_equal`, bound to the preparation hash and request hashes.
That validates these particular paired inputs only. It does not establish backend
identity for arbitrary text or supply independent experimental repeats. Both preparation
and calibration keep `causal_claim_ready=false` until a separately reviewed study
supports the intended claim. Calibration generation outputs are not accepted into
experimental suites, and their cost is additional recorded setup cost.

## Verification boundary

Offline tests use actual isolated generation to create a retained checkpoint including
real tool messages, then derive an incomplete prefix. They verify raw transcript
preservation, common suite/coverage, unknown-tokenizer rejection, exact local matching,
padding/truncation metadata and canonical ledger accounting with mocked API responses.
They also replay all three prepared initial suites to check equal starting coverage.
Mocked equal input usage verifies helper logic only; it is not backend calibration.
No paid calibration or causal experiment was run by this implementation task.

Verification on 2026-09-23: **11 tests passed in 17.24 s**; scoped Ruff and mypy passed.
The initial three-arm replay test exposed generated-file collisions with inherited
accepted tests; the coordinator fixed deterministic unused filenames and records each
candidate filename. Prefix extraction supports both that field and legacy round-based
filenames. Invalid final-suite checkpoints are also rejected as a common starting state.
These checks used local replay and MockTransport only; backend calibration remains
unverified until the root invokes the canonical helper on an actual paired request.
