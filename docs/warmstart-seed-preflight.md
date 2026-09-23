# Fixed-first-test warm-start seed preflight

Root completed the frozen20bbfb6 preflight with the fixed rule below. All three
seeds pass stable original-SUT execution and canonical-universe checks. No API calls,
generation protocol changes or runtime edits. Evidence:
`artifacts/warmstart-fixed-first-test-preflight/measured-v1/preflight.json`.

| Module | Seed targets covered / universe | Next selected callable | Scope covered / targets | Original statement heads deleted |
| --- | ---: | --- | ---: | ---: |
| codetiming | 38/46 | Timers.clear | 1/3 | 0 |
| flutils | 208/230 | bump_version | 70/82 | 15 |
| validation | 36/219 | is_palindrome | 1/25 | 0 |

Only flutils currently offers genuine next-view code elimination under this rule:
39→24 statement heads and1099→849 local source tokens. The other two scopes are
technically partially covered because import covered their definition headers;
this does not imply exercised function bodies or removable branches. Validation's
source395→357 token change retains all16 statement heads: it is excerpt formatting/
non-statement removal, not code elimination. This diagnostic motivates separate
statement-deletion and raw source-token accounting. A warm-start live campaign has
not launched and cannot substitute for the cold-start primary comparison.

## Uniform selection and transformation

For each of the three development modules, locate the unique v2 `full` / repeat-0 checkpoint, verify its checksum, take the first accepted candidate in recorded order, and require its code to match the committed suite filename. Within that exact file, retain the first source-ordered top-level `test_*` function **including every decorator, parameter case and assertion**. Preserve non-test imports, globals, fixtures and helpers. Remove only other top-level test definitions/classes by deleting their original text spans. The selected function's complete AST including decorators is checked unchanged, and a retained-original-line map is saved.

| Module | First accepted origin file | Selected intact function | Other test definitions/classes removed |
| --- | --- | --- | ---: |
| `codetiming/_timers.py` | `test_generated_0001.py` | `test_add_accumulates_values_and_statistics` | 4 |
| `flutils/packages.py` | `test_generated_0001.py` | `test_bump_version` | 12 |
| `string_utils/validation.py` | `test_generated_0000.py` | `test_string_and_full_string` | 8 |

These choices were made before running seed coverage. In particular, the entire parametrized flutils test remains intact. There is no attempt to reduce its cases to reach a favorable coverage band.

Unsupported structures produce `failed_no_substitute`: no top-level test function, ambiguous origin, cross-test references to removed names, dynamic namespace/collection calls, pytest collection hooks, conditional module-level test definitions, dynamically assigned test entries, or `test_*`-named fixtures. Runtime collection/import/instability failures likewise remain failures. This is a conservative static screen, not a proof against every possible dynamic Python collection behavior.

## Root execution command

Use the actual frozen `20bbfb6` runtime and a new output directory:

```bash
/root/miniconda3/envs/adaptive-testgen/bin/python \
  artifacts/warmstart-fixed-first-test-preflight/run_preflight.py \
  --output artifacts/warmstart-fixed-first-test-preflight/measured-v1
```

The script explicitly imports from `artifacts/worktrees/elimination-dev-v4/src`, verifies the frozen commit, and refuses an existing output directory. Root should run it in its working Bubblewrap execution context; the preparing agent does not request escalation or retry the previously blocked sandbox.

For each module, it checks original project and SUT environment fingerprints, records the canonical empty probe, and replays the fixed seed stably against immutable original source. It requires a passing seed, exactly equal probe/replay universes, canonical-source-v2 and source-integrity evidence. It then calls frozen `GenerationRun.active_context_target` directly with the existing config/source inputs, **without constructing a GenerationRun, model or ledger**. Frozen full/CFG/legacy/adaptive views are constructed for that exact next selection.

The report separately records whether the next selected callable is partially covered and whether the selected adaptive view actually deletes original statement heads after its token gate. A useful seed can still lead the module selector to an untouched callable; that outcome must be reported rather than changing the seed or selector. Module-level fallback and complete coverage are also recorded honestly.

## Artifacts and preparation evidence

- Runnable script: `artifacts/warmstart-fixed-first-test-preflight/run_preflight.py`.
- Latest preparation-only receipts: `artifacts/warmstart-fixed-first-test-preflight/prepared-v2/`.
- Earlier preparation receipt `prepared-v1/` is preserved; v2 adds the final fixture-name screen and complete origin/environment provenance contract.
- Each module stores the complete first accepted original file, transformed seed, transformation manifest, original checkpoint/code hashes, origin fingerprints and statuses. Measurement additionally saves full empty/stable execution reports and four counterfactual next-context views.

Preparation succeeded for all three fixed seeds. Five offline extractor checks verified intact parameterization/assertions, preservation of fixtures/helpers and rejection of unsupported cross-test/class-only/dynamic/test-named-fixture cases. None invokes Runner. There are currently **no seed coverage measurements or next-callable eligibility results** from this task. All outputs are new derived artifacts; originals are unchanged.
