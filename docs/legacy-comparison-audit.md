# Legacy mechanism and manuscript comparison audit

Read-only source audit on 2026-09-23. Legacy code commit:
`941028aaca0d5b68047550ad3a25d7cdb00136d0`; manuscript commit:
`644b8549c4ed2cf31611c65815e9353317a4a6eb`. Neither repository has a local
AGENTS.md/memory/memory.md; parent workspace guide and revision audit apply.
The active section TeX, rather than the existing PDF, is the manuscript authority.
No legacy source, historical outputs, paper, or upstream CoverUp files were edited.

## Current v4 executable mechanism (not the complete historical method)

Paths below are relative to
`../Coverage-Guided-Context-Reduction-for-LLM-Based-Unit-Test-Generation/`.

- `src/code_elimination4.py:77`, `get_context_lines`: starts at nodes matching
  uncovered line numbers and repeatedly follows **both** predecessor and successor
  edges from every visited node. This computes the union of weakly connected
  components containing seeds. It can walk backward to a branch predicate and
  forward into a covered sibling. This is not independent ancestor/descendant union.
- `_safe_cfg_nodes_for_code` builds the old `src/pycfg.py` graph and clears its node
  cache. `PruneTransformer` drops simple statements whose start line is absent;
  it retains structural headers and can invert an if condition or merge an elif
  into `not old_condition and new_condition`. `prune_function_ast:289` unparses the
  transformed AST, removing comments/blank lines and normalizing layout.
- `Elimination.eliminate:337` maps absolute missing lines into the extracted
  function's relative coordinates, and `get_new_sut` replaces its text span.
  `src/TG_for_source_file4.py:383–400` repeats this on the already reduced in-memory
  SUT and updates its span. Original coverage coordinates therefore cannot safely
  identify statements in subsequent reduced snapshots without a source map.
- `src/code_slicer.py:_generate_sliced_code:192` adds imports and selected definitions.
  For a class method it emits the **whole containing class** via `as_string()`.
  A reduced target-method count is therefore not the size of the sent code context.
- `TG_for_source_file4.py:169–176` constructs local dependency summaries via model
  calls; `prompt_generation:692` appends the complete precomputed dependency summary
  to the sliced code. The reducer does not shrink this summary when coverage changes.
- `generation_without_elimination:463` constructs a fresh `ChatGPTDialogue` inside
  every inner iteration. `prompt_generation` sees empty history and selects its
  initial-prompt branch, rather than the nominal uncovered-lines/error-feedback
  continuation branch. Reduction is triggered after at least two attempts when
  coverage exceeds the supplied pre-loop coverage. This differs from the paper's
  within-session feedback loop followed by a new reduced-context session.

Thus distinct mechanisms need separate labels: **historical v3 backward closure**,
**current v4 weak closure**, **paper-intended directed closure**, and **new adaptive
context policy**. The artifact evidence below establishes genuine historical code
elimination; the v4 probes must not stand in for the entire old method.
The current independent directed CFG reference corresponds more closely to the
paper algorithm than to legacy mixed-direction BFS.

## Historical v3 callsites and actual saved reductions

`TG_for_source_file3.py:11`, `TG_for_sf_wI.py:11`, `TG_for_sf_wD.py:11`, and
`TG_for_source_file_cc.py:11` import **code_elimination3**, whose
`get_reachable_lines:14` follows predecessors only. This mechanism can remove
already-covered sibling paths and downstream statements. By contrast the current
`TG_parallel_slices.py:6` imports TG4, which imports v4 weak closure. V3 creates one
dialogue before its inner loop (`generation_without_elimination:249`), retaining
feedback within a session; reconstruction starts a new session. Its elimination
call at lines 228–239 uses the original `self.sut` and original function span and
does not assign `self.sut = new_sut`; therefore the progressive-coordinate critique
of v4 must not be applied wholesale to v3.

Read `experiments.zip` in memory without extracting or modifying it. Archive SHA256:
`1c350f7ac4668fcdf30448c66c121e86c4a959df128aedc82af5c28c92f7f5e2`.
Its `slices/` subtrees contain 155 original slice_0 snapshots and four later
snapshots: three flutils snapshots and one thonny snapshot. These provide real
code-elimination evidence independent of historical coverage aggregation.

The flutils chain is
`experiments/flutils/slices/source_file_5/slice_0/slice_{0,1,2,3}.json`, all explicitly
mapped to **bump_version**, `D:/Code/llm_elimination/flutils/packages.py`,
`is_method=false`. Target spans are 169–268, 169–238, 169–231 and 169–229.

| Snapshot | Whole sliced code LOC | Whole AST statements | Target LOC | Target AST statements | Target tokens | Whole sliced-code tokens |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 189 | 113 | 95 | 39 | 1050 | 1847 |
| 1 | 164 | 94 | 70 | 20 | 811 | 1608 |
| 2 | 157 | 89 | 63 | 15 | 747 | 1544 |
| 3 | 155 | 87 | 61 | 13 | 681 | 1478 |

Tokens above were recomputed now with o200k_base on saved text; they are not provider
usage. AST statement counts include the target FunctionDef. Crucially, snapshots
are already sliced before stage 0: this is **intra-function elimination**, not
module-to-method narrowing. Snapshot 0→1 removes `hold = []`, the major-bump
assignment, covered minor/patch alternatives, `out = '.'.join(map(str, hold))`,
and `return out`; it rewrites the retained minor guard to
`if not bump_type == _BUMP_VERSION_MAJOR and bump_type in _BUMP_VERSION_MINORS:`.
Stages 2 and 3 remove further minor and patch branches. These are real statement
and condition changes, not formatting. The final target token reduction is 35.14%;
whole sliced-code reduction is 19.98%, with 797 support tokens unchanged.
Deleting the return/definitions also shows why this old view cannot be assumed
semantics-preserving; its compactness benefit is nevertheless directly observable.

The thonny chain is
`experiments/thonny1/slices/source_file_4/slice_0/slice_{0,1}.json`, mapped to
**perform_python_return**, `D:/Code/llm_elimination/thonny1\\codeview.py`,
`is_method=false`, source spans 438–542→438–439. Whole sliced code shrinks
110→49 LOC, 81→25 AST statements, 746→179 tokens, but the target becomes
`def perform_python_return(text: EnhancedText, event): pass` (59→2 LOC,
565→13 tokens). This is a degenerate reduction, not evidence of preserved useful
context; count it separately rather than rewarding its large percentage.
No class-method before/after chain exists among these four saved reductions.

Saved snapshot hashes (SHA256 archive entry bytes):

- flutils 0: `76b779e13f8bffc53aaecde09b5f9e8d6a3b81b66dec6313bd061ecf56f9dce1`
- flutils 1: `78475c45cd010de40f73c53370a337cb73f14b548c5a9885e4afef46b61437db`
- flutils 2: `fb63b10201fe559cb1e5275838c5a9d061f239c494db9fad8e0d300e7c8aa705`
- flutils 3: `75c41ff7cd99de4f6793f2b292a05bfb5c1e655a5875089cc4ea1baab7bce7ca`
- thonny 0: `b9dfae968634990ebc1c512d51a9a0cae95001350fac137f6c0d2e7efead71c4`
- thonny 1: `b05b53999c1a8d941b50b04c3a1d8fa0f21f3ad57dc64ac570e7a698768f420e`

`logs/llm_interactions.jsonl` contains 2,434 requests, all with empty metadata.
Exact substring matching finds 31 requests containing archived original sliced
code, including flutils bump_version stage 0 at **line 1547**. None contains one
of the four later saved slices exactly. Thus the archive proves constructed
before/after code; this log does **not** establish that those particular reduced
snapshots were transmitted. Unqualified names such as parse/compose/run recur
across different modules, so grouping by name alone would create false reductions.
V3 now saves `slice_el_N.json`, whereas the archive contains `slice_N.json`; no
commit/run receipt ties those archived reductions to the exact current generator.
Their transformations are consistent with v3 backward pruning, but attribution to
an exact producing commit remains unverified.

For the primary controlled port, preserve backward-to-uncovered elimination and
branch-guard simplification, not just a weak-component surrogate. Reconstruct from
immutable original code; retain predicates and data definitions required by kept
statements; explicitly decide whether downstream return/oracle context remains.
Those guards improve on legacy behavior and must be named as an adaptation.
Compare code-only normalized AST statements/tokens and total actual payloads; keep
original legacy snapshot pairs as mechanism fixtures, never as valid-test results.

## Where apparent old reduction comes from

Executed the legacy helper directly with `PYTHONDONTWRITEBYTECODE=1`, importing only
its graph/pruner code into the explicit development Conda interpreter. No model,
coverage runner, or old result aggregator was invoked.

| Probe | Seed | Original LOC | Rendered LOC | Observation |
|---|---:|---:|---:|---|
| If/else diamond assigning 1 or 2 then returning | true assignment | 6 | 6 | Covered sibling retained |
| If/early return, then final return | final return | 4 | 4 | Earlier return retained |
| Same early-return function with comment and blank line | true return | 6 | 4 | Only comment/blank normalization removed |
| Return followed by unrelated assignment | return | 3 | 3 | Old graph retained even the following assignment |

The connected-component definition proves that a fully represented, connected
function cannot lose represented statements through this closure. Actual lexical
shrinkage can still arise from AST rendering, initial method/dependency extraction,
and pruning lines absent from the old CFG or in disconnected components. Missing
CFG representation must not be presented as validated semantic irrelevance.
These probes do not establish the provenance of historical table numbers.

## Manuscript goals versus historical numbers

Active `sections/3_method.tex:198–215` specifies, for each uncovered line,
`BackwardReachable(G,u) ∪ ForwardReachable(G,u) ∪ {u}` followed by reconstruction.
Its surrounding prose describes retaining execution context and removing irrelevant
covered code. Plain CFG reachability does not establish feasible paths, data
influence, minimality, or semantic preservation; those stronger descriptions are
not verification properties of either implementation.

Active `sections/4_experiments.tex` asks: RQ1 coverage; RQ2 context size; RQ3 iterative
process; RQ4 execution correctness. Its RQ2 table compares **original target method
versus final slice**, not all actual request payloads or cumulative billed tokens.
Reported rounded averages are 656→543 tokens (17.23% reduction) and 82→58 LOC
(29.27%). Per-project displayed token reductions range from 2.61% (mimesis,
459→447) to 31.19% (flutils, 670→461). The worked RQ3 example says 50→20→15 LOC
(60%, then 70% reduction from original). RQ1 displays mean line coverage 74.62%
and mean branch coverage 70.63% for the proposed method. These are manuscript
claims, **not reproduced results or binding new-study acceptance thresholds**.
The paper imposes no numeric noninferiority margin or minimum request-token saving.

The parent revision audit identifies old cross-method uncovered-count substitution
in `src/exp_result.py:88–94`, best-of-chance reporting, and coverage/validity issues.
Their impact on particular tables remains untraced. Do not import that aggregator,
reuse historical percentages as new evidence, or attribute reduced final-method
size to lower cumulative spending without examining actual sent messages.

## Controlled comparison contract

Recommended primary reusable strategy after tracing historical variants:
`legacy_backward`, preserving the historically shrinking v3 predecessor-only
mechanism, with guarded reconstruction and original coordinates. Keep a secondary
`legacy_weak_cfg` diagnostic for the current v4 implementation. Neither is a
reproduction of historical runs. The following weak-closure contract applies only
to that secondary diagnostic. On the same immutable
original source and target selection as the new strategy, form weak components
using a fixed graph and retain all component lines containing uncovered seeds.
Use the new renderer, stable line maps, support context, original-SUT sandbox,
coverage universe, budget and repeat protocol. Record graph-provider identity:
using the new graph isolates closure choice; porting the old PyCFG would be a second
separately named parser/graph compatibility experiment. Do not silently call the
new-graph version byte-for-byte old behavior.

For branch targets, explicitly map outgoing branch sources and positive successor
lines to seeds; synthetic exits map to their original branch source. This is a
new adaptation because the old reducer consumes uncovered lines only. Unsupported
constructs should conservatively fall back to full target context with a reason.
Keep closure comparison on identical rendering (including comments and blank lines)
to avoid crediting formatting removal to the graph algorithm.

Compare `legacy_backward`, optional `legacy_weak_cfg`, and the paper-intended directed CFG reference against
full context and the new compact policy. Hold session reset/dependency policy fixed
for the mechanism contrast; study those knobs separately. Do not port the old
fresh-dialogue-every-turn behavior, coordinate mutation, best-of-chance aggregation,
or invalid-suite coverage into the controlled reference.

## Acceptance criteria for new evidence

Before a paid pilot, run offline paired views of identical `(original source,
missing targets)` states sampled from real completed traces. Confirm actual payload
code shrinks on the targeted cases, all retained source coordinates are valid, and
unsupported/fallback cases are counted. Report target-code tokens, support tokens,
dependency tokens, history/feedback tokens, and total sent input separately. Measure
requests actually sent, not just a proposed view or the final reduced method.

A useful **proposed engineering gate**, to freeze before observing pilot2 outcomes,
is at least 10% median target-code-token reduction on predeclared eligible reduction
states, with positive total-input-token reduction on that same paired state set.
Count unreduced/fallback states in the all-state result; also show the eligible
subset. This threshold is a new design choice, not derived from the old table.
A policy that saves target code but expands total input fails the payload-benefit
claim even if it remains a useful control.

For modulepilot2, compare independently repeated, paired valid final-suite line
and branch coverage and actual cumulative input/cost at equal budgets; retain
provider failures and exclusions. A reasonable proposed pilot noninferiority gate
is no more than a 2 percentage-point mean coverage loss on either metric, while
reducing actual cumulative input tokens. Freeze the margin before the new outcomes.
Small pilots can select/debug a policy but cannot establish formal noninferiority;
formal evidence should use project-cluster intervals against the frozen margin.
Also report gained covered targets per input token and coverage versus cost/time,
since different iteration counts can reverse a per-request saving. Preserve all
pilot variants/results and freeze the chosen mechanism, eligibility rules, budget,
strata and metric definitions before the formal benchmark.

## Implemented controlled legacy port

`context/legacy.py` exports
`build_legacy_context(source, qualname, missing, *, path=None) -> ContextView`.
It implements v3's predecessor-only closure, empty-true-branch inversion and
combined `not previous_condition and elif_condition` guards. The fixture for
bump_version uses the exact major/minor guard and assignment fragment from archive
snapshot 0 and checks the snapshot-1 guard form; only its function signature is
reduced for an isolated mechanism test.

Explicit implementation differences from historical execution:

- The shared modern statement CFG fixes graph exit handling and avoids old global
  graph caches; this isolates predecessor elimination but is not a PyCFG replica.
- Every view starts from immutable original source. Expressions are atomic: v3's
  generic visitor could delete expression children based on their separate line
  numbers; the port preserves valid multiline expressions.
- Branch targets add the original decision and any positive in-scope successor;
  exits seed their decision. Historical input was line-only.
- Shared analysis rejects unsupported constructs (try/finally, async, decorators,
  comprehensions and others), unresolved targets and module/class scopes by
  returning full context with a reason. It does not silently produce pass-only
  functions. Empty retained loop bodies receive a syntactic pass.
- It deliberately does not add all downstream returns or data-dependency closure:
  these would alter the backward-only comparator. Unselected suffixes may disappear
  exactly as in the saved bump_version reduction. No semantic-equivalence claim is
  made and generated tests execute only the original program.
- Shared import/class-constructor support is retained separately. This differs from
  the old whole-class slicer and must be held fixed across controlled policies.
- AST-rendered lines all have `line_map=None`, preventing claims of verbatim source
  identity. `statement_origins` maps each rendered statement header to its original
  source line, and `rewrites` identifies changed guards. Retained original line IDs,
  seeds, closure, graph-provider name and immutable source hash remain explicit.

Six scoped tests pass (including synthetic-pass identity exclusion): branch/suffix elimination, archived bump guard fragment,
multiline expression and constructor support, loop break/branch exits, and explicit
unsupported/unresolved fallback. Ruff and scoped mypy pass. No model calls were
needed. Full module reduction requires the caller's separate per-function policy;
this function alone intentionally falls back at module scope.

For paired AST auditing, `original_statement_lines` and `retained_statement_lines`
contain unique original body-statement starts (no target FunctionDef wrapper). The
retained list is derived from the final rendered AST, not the larger closure set.
Synthetic passes are excluded and have null original_line in statement_origins.


Fairness refinement: opaque try/except/finally/with blocks and lambda/comprehension
expressions no longer force whole-function fallback. They remain intact whenever
the backward CFG retains their enclosing statement, enabling elimination elsewhere.
Historical PyCFG had no on_try/on_with handler (unknown nodes simply returned
predecessors); reproducing omission of those regions would exaggerate reduction.
Decorators, asynchronous constructs, nested definitions, unresolved targets and
other unsupported graph cases still fall back. This supersedes the earlier blanket
Try/comprehension fallback description above. No legacy implementation was vendored:
the legacy repository has no root LICENSE; its PyCFG header references an external
FuzzingBook license. This port independently implements the described algorithms.

A fresh read-only probe used the entire archived 95-line bump_version target,
not only the small test fragment. Seeds [51,52,53,66,70,72] were inferred by matching
assignment ASTs retained in archived final snapshot 3 to original snapshot 0.
The controlled view has no fallback and shrinks 1050→691 o200k tokens, 38→13
body statements (FunctionDef excluded), with two merged guards. The archived final
is 681 tokens. These inferred seeds are mechanism evidence, not recovered coverage
inputs. The target itself contains no Try; such helpers are outside it. Modern
AnnAssign representation explains one retained statement difference from the old
pruner. This result shows the controlled baseline retains useful historical pruning.

`retained_predicate_lines` additionally tracks original guards absorbed into merged
expressions; these guards legitimately no longer have standalone statement starts.
`retained_target_seed_lines` uses both retained statements and predicates. If pruning
would discard a requested decision entirely, return full original context instead.
Nine scoped tests pass after the fairness/target-identity refinements.

Fallback hardening: every legacy view now starts from full original text and only
replaces it after successful reconstruction, so even newly detected empty-body or
discarded-predicate failures preserve full retained lines and line_map. Positive
branch destinations inside opaque statements map to their enclosing graph owner,
recorded as destination_statement. Eleven scoped tests cover these boundaries.
