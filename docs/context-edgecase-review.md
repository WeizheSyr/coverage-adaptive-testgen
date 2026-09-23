# Adaptive separator edge-case review

Read-only runtime audit of commit `5fb88af`, 2026-09-23. No source/tests changes, experiment mutation or API calls. The development pilot remains associated with its immutable runtime.

Confirmed defect: `context/adaptive.py::separators` recognizes only a stripped line beginning exactly `else:`. Python permits whitespace and explicit line continuation between the keyword and colon. When a retained else-body follows an omitted first body, its missing separator makes it appear governed by the opposite condition.

Minimal valid source, criterion original line 5:

```python
def f(x):
    if x:
        return 1
    else :
        y = 2
    return y
```

Observed retained lines: `[1, 2, 5, 6]`. The renderer shows `if x:`, an omission marker for lines 3–4, then `y = 2`; the original `else :` is lost. The selected executable target itself remains retained, so target-retention checks alone do not detect this structural error.

All tested inputs passed `ast.parse` before rendering:

| Separator form | Result |
| --- | --- |
| `else :` | Missing; incorrect visible guard |
| `else` + tab + `:` | Missing; incorrect visible guard |
| `else` + backslash-newline + `:` | Both header lines missing; incorrect visible guard |
| `else: # alternate` | Preserved |
| Blank/comment lines before/after normal `else:` | Separator preserved; comments/blanks may be omitted |
| `else: y = 2` | Preserved as the indivisible retained statement line |

Spaced-colon and backslash-continuation failures reproduce for `if`, `for`, and `while`; multiline `elif` followed by spaced `else` also loses the final separator. Ordinary multiline `elif` headers are represented by their AST If node and remain intact. Try/With/Match are whole opaque regions, so their internal delimiters are not independently pruned by this implementation.

Recommended bounded fix after root coordinates the next runtime version: identify the `else` NAME token and its following colon token at the compound statement's indentation, inside the original interval after its first body and before its else-suite first statement. Retain every original physical line from keyword through colon, including explicit continuations. A simple whitespace regex misses line continuation. Do not confuse nested else tokens, identifiers in strings/comments, or an `elif` AST node with this separator. Same-line else bodies are already retained atomically and should remain so.

Required regressions: if/for/while crossed with spaced/tabbed/continued separators; nested if/elif/else; same-line else body; comments and blank gaps; original-coordinate map exactness. Add a structural assertion that every shown else-suite has its actual original separator, in addition to criterion retention. Original SUT and coverage universe stay unchanged; this fix changes prompt rendering provenance, so do not silently mix it into the frozen pilot.

## Coordinated main-worktree fix

Root authorized changes only in main `context/adaptive.py` and `tests/test_adaptive_context.py`; the active `5fb88af` worktree was not changed. Separator discovery now tokenizes the original source, matches the `else` keyword and its following colon token, and retains the complete physical line span at the owning compound statement's indentation. It handles spaces, tabs and explicit backslash continuation, while excluding comment/string text from keyword matching.

Ten new regression cases cover if/for/while crossed with spaced, tabbed and continued separators, plus nested multiline elif/spaced else with comments. Existing three ordinary else regressions remain. Verification: 52 adaptive + v1 context tests passed in 0.24 seconds; Ruff and mypy passed for the owned files.

The three development SUT files listed in `configs/module-elimination-dev-v2.json` contain **zero affected else separators**, checked using the same token-level keyword/colon recognition against the old string predicate. Thus this particular defect does not invalidate those frozen development source views; it still requires a separate corrected runtime provenance for held-out evaluation.

| Original module | Else headers | Affected | Source SHA256 |
| --- | ---: | ---: | --- |
| `codetiming/_timers.py` | 1 | 0 | `dddcb722feb108ef1285ec4b3e4c569780db5c5e79d292ea7983700bf5f7bbac` |
| `flutils/packages.py` | 12 | 0 | `e3046541d9785f5e7dcc794d70fad16f8b454094b9fabc30802cbf768a72b236` |
| `string_utils/validation.py` | 0 | 0 | `d625c7caffd81143c0c4fd866ee604b519f646d365993835b6bb24203df368bc` |

This is a syntax-specific impact check, not a general proof of renderer or experiment correctness. No paid calls were made.
