# Actual sent-context audit

This audit reads existing original primary-pilot and extension checkpoints,
request payload files and the canonical campaign ledger. It makes **zero API
calls**, does not regenerate prompts with the current engine, and does not
replace recorded inputs with newly designed contexts.

```bash
conda run -n adaptive-testgen python scripts/audit-sent-contexts.py \
  --runs artifacts/pilot-v1 artifacts/pilot-extensions-v1 \
  --audit-dir artifacts/api-calls --ledger artifacts/api-budget.json \
  --output artifacts/context-audit-new
```

The output must be a new directory. It contains `audit.json`, `summary.json`,
`runs.csv`, `requests.csv`, and `contexts.csv`. Intermediate `context-audit-v2`
(which initially left module target reconstruction unknown) and
`context-audit-v2-complete` are preserved. Completed evidence is
`artifacts/context-audit-v2-final/`.

## Exact linkage and measurement boundaries

The historical user prompt is reconstructed from each saved context's source,
support and dependency records, the initial coverage and accepted coverage
snapshots, and saved active-target coordinates. A context is linked only when
**the complete recorded user-message string equals that reconstruction**. Similar
source text or matching token counts are insufficient. Duplicate exact contexts
remain ambiguous. Missing audits and unmatched requests prevent a confident
unused-context classification. This parser explicitly targets the historical
prompt format; later formats must get an explicit parser before claims are made.

The last exactly linked user prompt is the active context. Older prompts and
assistant/user feedback form history; function calls/results form tool material.
Source, support, dependency, scaffolding, system, history, tool and unknown are
mutually exclusive current-payload component categories. Historical support
estimates are additional overlapping diagnostics, not added to those categories.
The constructor/literal features describe recorded content rather than assumed
semantic necessity. Large dependency literals are classified as docstrings only
when their parsed value exactly matches a docstring in the saved dependency source.

Sizes include UTF-8 bytes and local `o200k_base` token estimates. Independently
tokenized pieces do not sum exactly to serialized-message tokenization or provider
input usage. API input/cache usage is reported separately. Source retention is
relative to the first constructed source view of the same run, not a causal
compression effect; whole-module runs can later switch active callables. Exact
full-source equivalence is established separately by equality with a saved
`strategy=full` view with the same original-source hash.

Request ordinal is the ledger-time ordering of requests, not generation round.
Context creation round comes from accepted-candidate sequence. Reset-session
index follows that context sequence; retain remains session zero. This is explicit
sequence reconstruction, not an invented historical checkpoint timestamp. Final
checkpoint message equality is also recorded separately.

## Recorded findings: primary 72 plus extension 16

- **88 runs, 220 recorded requests; all 220 complete user prompts matched
  uniquely.** No ledger requests lacked their audit files.
- **171 contexts were constructed; 108 appeared in requests and 63 were never
  sent.** Counting all constructed contexts would overstate realized reduction.
- 207 requests have completed usage; 13 retain unknown ledger/audit status.
  Known API input tokens total **715,528**. Unknown requests are not assigned zero
  usage and are not reclassified as successful calls.
- Of **112 CFG request occurrences, 94 sent text exactly equal to a saved full
  view** with the same source hash. Of 102 sent occurrences with fallback reasons,
  100 match a saved full view. Fallback labels alone are therefore not the proof;
  exact text comparison supplies the evidence.
- Local component estimates across all 220 requests: source **134,347**, support
  **37,991**, dependency **152,132**, history **215,365**, target/header scaffolding
  **149,709**, system **17,380**, and tool material **17,634** tokens. Unknown
  component content is zero. These are descriptive estimates, not billed totals.
- `bump_version` accounts for 81 requests and contributes 107,812 dependency and
  169,239 history tokens. It dominates these overheads and deserves a targeted
  per-task analysis before generalizing to the benchmark.
- Dependency summaries in 67 requests contain large string constants; 87 literal
  occurrences are verified original docstrings. The longest identified values are
  555 characters (`is_number`) and 520 (`is_camel_case`), followed by 410
  (`is_full_string`). Their presence is measurable explanatory-text duplication,
  not evidence of necessary behavioral constants.
- `Timers.add` support contains its class constructor in all 32 request
  occurrences: support contributes 2,912 tokens versus 1,688 target-source tokens.
  This support may be needed to construct the object. Repeated older prompt
  support contributes another 3,198 tokens across the entire audit; preserving
  necessary state while avoiding repeated support is the appropriate question.

## Fix priorities before a new pilot

1. Improve CFG handling of unresolved coordinates and unsupported syntax so the
   actual sent source changes. Preserve conservative original-program execution
   and test the specific fallback cases; do not simply clear fallback labels.
2. Remove verified docstring constants from dependency summaries, then budget
   dependency/header scaffolding as well as target source. Keep behavior-relevant
   constants and include enough imports/class state to support valid generation.
3. Measure retained-history and repeated-support costs explicitly. The 79 retain
   requests carry 146,488 history tokens; 141 reset requests carry 68,877. These
   unequal, mixed-task request totals are diagnostic, not a controlled causal
   comparison of policies.
4. Run the same audit on the next frozen pilot and compare actual sent components,
   fallback/full-text equivalence, validity and coverage. Never count a final
   unsent reconstructed view as a successful context reduction.

Four focused tests cover exact linkage, component byte partition, near-match
rejection, missing-audit uncertainty, duplicate-context ambiguity, module selection
and exact docstring-literal identification. Scoped Ruff/mypy and those tests pass.
