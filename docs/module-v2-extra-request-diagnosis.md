# Why adaptive used additional requests in development pilot v2

The extra calls comprise **more failing candidates, more small accepted gains,
and two redundant passing candidates**. Missing output context is directly
implicated in a few validation examples, particularly `is_slug`, but the artifacts
do not support attributing every extra call to code elimination. Several failures
occur with complete source or contradict an expression that was visibly sent.

This is an offline examination of the frozen `5fb88af` development run. No model
calls or source changes were made. All 36 task outcomes were counted previously;
this detailed comparison inspects full versus adaptive on flutils and validation:
12 runs and 93 candidates. Every candidate was uniquely linked to its recorded
request by exact extracted response code (or exact formatting error) and usage;
its active context comes from the earlier exact complete-prompt audit.

Evidence is in `artifacts/reports/module-elimination-dev-v2-extra-request-diagnosis/`:
`candidates.json` preserves complete sent views, generated tests, execution output,
request paths and checkpoint hashes; `per-run-summary.json` contains counts and
gains; `extract.py` records the extraction procedure. Rounds below are zero-based.

## Accounting for all extra requests

| Module / strategy | Calls / candidates | Failed | Passed, no gain | Accepted |
|---|---:|---:|---:|---:|
| flutils full | 9 | 4 | 0 | 5 |
| flutils adaptive | 19 | 9 | 2 | 8 |
| validation full | 28 | 10 | 0 | 18 |
| validation adaptive | 37 | 15 | 0 | 22 |

Thus flutils's ten additional calls are five extra failures, two passing/no-gain
candidates and three extra accepted steps. Validation's nine additional calls are
five extra failures and four extra accepted steps. Codetiming contributes no
call-count difference: six each. These focused runs have no transport retry or
unknown request; all request attempt indices are zero. Full and adaptive each
have two format-repair requests in validation. No import failure was observed.

The repeat-level decomposition prevents one outlier from standing for all runs:

| Module | Repeat | Full calls (failed / no-gain / accepted) | Adaptive calls (failed / no-gain / accepted) |
|---|---:|---|---|
| flutils | 0 | 2 (1 / 0 / 1) | 5 (2 / 0 / 3) |
| flutils | 1 | 4 (2 / 0 / 2) | 4 (2 / 0 / 2) |
| flutils | 2 | 3 (1 / 0 / 2) | 10 (5 / 2 / 3) |
| validation | 0 | 7 (2 / 0 / 5) | 12 (5 / 0 / 7) |
| validation | 1 | 10 (4 / 0 / 6) | 14 (5 / 0 / 9) |
| validation | 2 | 11 (4 / 0 / 7) | 11 (5 / 0 / 6) |

Flutils post-gain accepted coordinate increments are full `[12,10]`, adaptive
`[12,4,2,10,2]`. Validation's post-gain increments are mostly two coordinates per
accepted candidate: 15 such accepted steps for full, 19 for adaptive. Initial
validation accepted gains are full `[210,206,204]` and adaptive `[204,202,209]`
(repeat order). These are historical recorded set increments, **not corrected
coverage denominators**; flutils's known 228→230 universe issue prevents using
these increments to claim valid final coverage rates.

## Concrete oracle/context evidence

### A missing regex definition led to explicit guessing

Adaptive validation repeat 0, run `9328122fb8583f67763ab5c7`, round 9, had an
`is_slug@532` view ending with `return re.match(rex, input_string) is not None`.
The actual regex assignment at original line 550 was absent. The recorded response
begins: “Need craft tests infer missing rex construction lines omitted.” It then
returns prose instead of executable Python, producing `invalid syntax`.

After format repair, round 10 generated a rejection case containing
`"two--hyphens"`; execution reports `assert True is False`. The original omitted
expression uses `re.escape(separator) + r'*?'`, allowing repeated separators.
Adaptive repeat 1, run `33d38032db22d24d42e47ac6`, round 12 similarly expected
`is_slug('my--blog', separator='-')` to be false and received true.

This is specific evidence that a return expression naming an omitted local
variable does not communicate its output condition. It supports a small local
output-definition addition. It does not prove that restoring the definition
would eliminate every failure or reduce overall campaign calls.

### Snake-case regex construction was omitted, but full also erred

Adaptive validation repeat 1, run `33d38032db22d24d42e47ac6`, round 7, receives a
view with `return r.match(input_string) is not None` but without `r`'s assignment,
`re_template`, or separator escaping/construction. Its generated assertion
`is_snake_case("foo_bar", "") is False` raises `re.error: nothing to repeat at
position 19`. Repeat 2, run `1ea49b4c5716a3d72cc15c32`, round 4 has the same empty-
separator error. This information was absent from adaptive's actual source view.

However full repeat 2, run `a0ab000f20c6fddc1f95f53d`, round 6 makes the same
empty-separator mistake with the complete function. The shared mistake limits
any causal claim. Restoring regex construction may improve the available oracle
information; its effect must be tested rather than assumed.

### Pangram mistakes occurred despite a visible decisive expression

Adaptive validation repeat 0, run `9328122fb8583f67763ab5c7`, round 6, visibly
receives:

```python
return set(SPACES_RE.sub('', input_string)).issuperset(set(string.ascii_lowercase))
```

It nevertheless expects uppercase `"ABCDEFGHIJKLMNOPQRSTUVWXYZ"` and
`"Pack my box with five dozen liquor jugs!"` to be true. Both fail. The code does
not lowercase the input. Adaptive repeats 1 and 2 also make uppercase/capitalized
pangram mistakes. Full repeat 1, run `5727b5dd5e747daf5964b336`, rounds 6–7, and
full repeat 2, run `a0ab000f20c6fddc1f95f53d`, round 8 show related incorrect
expectations with full function source.

These examples contradict an explanation based solely on removed return context.
The model is applying familiar intended behavior instead of reading the actual
implementation. Adding already-visible return text would not address the missing
information because it is not missing in these cases.

### Version-string mistakes are mixed, not uniformly output omission

All three adaptive and all three full flutils repeats fail their first candidate
while receiving a whole-module reference view. Examples include assuming invalid
empty versions raise `ValueError` when the actual failure is
`AttributeError: 'StrictVersion' object has no attribute 'version'`, and predicting
the wrong minor/prerelease transition. Those initial failures cannot be attributed
to adaptive code removal.

After gains, adaptive bump-version views do contain a bare `return out` while
omitting the original `out = '.'.join(map(str, hold))` definition. That is a real
oracle-information gap. But repeat 2, run `1e74c6f492f17c11651ff9f8`, round 2 also
visibly includes `if ver_info.minor.pre_txt: hold = [ver_info.major.num,
ver_info.minor.num]`, yet predicts `bump_version('1.2a3', 1, None) == '1.3'`;
execution returns `'1.2'`. Restoring the final join alone does not explain this
misreading of the visible branch. Full repeat 1, run
`2f3c333b20f54c2dc9f7b348`, round 2 also makes an incorrect prerelease prediction.

Flutils failures before any gain are 3 versus 3; after gain they are adaptive 6
versus full 1. This concentrates the excess in reduced contexts but does not
separate output omission, oracle reasoning errors and model variation. A targeted
ablation of local output definitions is justified; a blanket causal conclusion
is not.

## Repeating covered behavior

Adaptive flutils repeat 2, run `1e74c6f492f17c11651ff9f8`, rounds 6 and 7 produce
**byte-identical test code**. Both pass and add zero observed targets. The second
request explicitly contains `Candidate passed but no stable new coverage.` The
generator nevertheless repeats the same parameterized minor/prerelease tests.
These two calls are direct evidence of repeated already-covered behavior.

No focused candidate contained an exact normalized AST test-function duplicate
of a previously *accepted* function. That is a narrow syntactic check, not proof
that other candidates did not test semantically overlapping behavior. Accepted
candidate gains and both passing/no-gain outcomes are preserved separately.

## Implications for the next change

1. Add narrowly bounded local definitions for output expressions such as `rex`,
   `r`, and `out`. Preserve the code-deletion comparison and measure the additional
   context; do not restore every possible upstream assignment indiscriminately.
2. Detect exact repeated responses following no-gain feedback and provide an
   explicit remaining-target instruction. The current generic no-gain message
   demonstrably did not prevent a duplicate.
3. Keep oracle-error handling separate from source availability: familiar
   pangram/credit-card/slug conventions can conflict with actual code even under
   full source. Failed assertions should expose the actual returned value and
   precise remaining targets without suggesting that the SUT be changed.
4. Shared dependency-docstring removal and compact target formatting may reduce
   request size, but this diagnosis supplies no evidence that they explain the
   additional call count. Evaluate them as common harness changes, separately
   from the targeted source-elimination change.

No statistically significant or general causal conclusion follows from these
three repeats. The evidence identifies concrete failure mechanisms and
counterexamples to overly broad explanations before another development pilot.


## Implemented bounded output-context follow-up

After the diagnosis, the root agent approved a main-only policy revision,
`adaptive_bounded_output_v3`. Frozen v2 generation and evaluation worktrees are
unchanged. Allowed nodes are the criterion seeds and their CFG predecessors or
successors. Output definitions must lie in this region and reach the relevant
consumer. Their reads/control parents are followed recursively; related calls,
attribute/subscript stores, augmented assignments and direct local aliases are
retained conservatively. Definitions in an already-covered sibling that cannot
reach the criterion are not recovered merely because both branches join at a
return. Unavailable local definitions are explicit metadata, not a completeness
claim. Arbitrary Python alias/effect analysis remains outside this heuristic.

The implementation records allowed, definition, effect, predecessor and added
output-statement lines, plus unresolved locals. It preserves original text and
coordinate maps. Tests that formerly required dropping `log(value)` now retain
that call because an unknown call may affect the returned object; unrelated calls
without relevant arguments remain removable.

Matched frozen development snapshots now restore slug's regex assignment and
snake-case's `re_map`/template/compiled-regex chain. These views grow from 5 to 6
of 6 statement heads and 5 to 8 of 8 respectively. Five distinct post-gain
bump-version states retain 24, 19, 14, 21 and 21 of 39 heads; the former broad
39-of-39 output expansion does not recur. The critical repeat-2 snapshot restores
line 291 while excluding covered sibling assignment line 255. The complete
112-context before/after evidence is
`artifacts/reports/module-elimination-dev-v2-extra-request-diagnosis/bounded-output-v3-comparison.json`.

The extra information costs tokens: the observed slug view grows from 171 to 214
local tokens and snake-case from 225 to 337. No new model run has established that
this change actually prevents their failures. Forty adaptive tests cover the
policy, including three optional original-artifact regressions and always-present
synthetic equivalents; Ruff and mypy pass. One attempted broader test invocation
used a nonexistent `test_context.py`; it ran no tests and was corrected to the
actual context-view test path.

The final pre-freeze addition is a deterministic **source-only no-expansion
gate**. It uses local `o200k_base` tokenization with special-looking source
strings treated as ordinary text; the reduced proposal is selected only when
strictly smaller than the original target. Otherwise the actual view is the full
original source with truthful full coordinates/statement counts and regenerated
identity-aware support. Existing structural fallback reasons take precedence;
otherwise the reason is `no source token saving`. Proposed deletion and output
closure diagnostics are retained under an explicitly unused-proposal record,
never counted as sent reduction. This decision uses input text alone, before
new generation outcomes, and is applied only to the disclosed adaptive policy.

The final immutable comparison is
`bounded-output-v3-selected-comparison.json` in the diagnosis artifact directory,
with an implementation hash. Across all 112 historical sent-context instances
(18 unique states), 17 select a reduced proposal, 95 select full source, and none
expand source tokens. Slug selects 174 full-source tokens rather than a
214-token marked proposal; snake-case selects 284 rather than 337. The five
post-gain bump-version states still retain 24/19/14/21/21 of 39 heads, using
943/840/714/885/885 tokens against 1,099 full-source tokens. Thus output definitions
are visible without rewarding marker inflation. Native support and complete
request sizes remain separate measurements; the gate does not promise a bound
on either. Final verification: 42 adaptive tests and 29 existing view/legacy tests
pass (71 combined), with Ruff and mypy clean. Mechanism tests inspect the raw
proposal explicitly; separate public-API tests verify the chosen view and gate.
