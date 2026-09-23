# A real code-elimination example: `flutils.bump_version`

The recorded adaptive v3 prompt reduces the original **39 statement heads to 21** while retaining the four remaining coverage criteria. This is actual sent code elimination, not merely a shorter comment or token estimate. It is one illustrative context, not an effectiveness comparison across methods.

Selection was fixed in advance: the first `(run_id, context_index)` in sorted order among actual `sent_exact` adaptive v3 `bump_version` contexts with genuine statement deletion. The selected run is `1243a22f0ab42ad1470b98c1`, context **1**, target `bump_version@169`. It was not selected for maximum savings.

## What the model still needed to cover

The original function occupies lines **169–292** of `flutils/packages.py`. Its 39 original AST statement heads include the function definition and docstring. The remaining criteria were:

| Kind | Original coordinate | Source meaning |
| --- | --- | --- |
| Line | 233 | Assign the major/minor components when an existing minor prerelease is finalized |
| Line | 289 | Construct the first beta suffix for an incremented patch version |
| Branch | 232 → 233 | Take the truthy existing-minor-prerelease arm |
| Branch | 283 → 289 | Take the final `else` rather than the existing-beta arm |

The source retains the original setup calls, original guards and these assignments. Bounded output evidence also retains selected definitions needed to explain the returned version string. Source code is never replaced at execution time: generated tests import the unchanged original module.

## What actually disappeared

The actual sent view removes these original statement heads:

| Removed region | Original lines | Why it is outside the selected criterion paths |
| --- | --- | --- |
| Major-version result assignment | 229 | The remaining criteria concern minor finalization and patch beta creation |
| Minor alpha/beta construction and its `hold` assignment | 237–255 | These sibling prerelease-construction paths do not lead to either remaining assignment |
| Ordinary patch-version result construction | 258–265 | The targeted patch branch is prerelease beta creation |
| Patch alpha construction | 272–278 | It belongs to another prerelease type |
| Existing patch-alpha conversion assignment | 281 | The remaining branch goes through the final patch-beta `else` |

Ranges above summarize regions; [removed-statements.json](../artifacts/code-elimination-worked-example/removed-statements.json) lists all **18** deleted statement heads with their exact original line and source text. Predicate headers can remain even when their bodies are omitted; this count is original statement-head retention, not a claim that the excerpt is executable or semantically equivalent to the full function.

For example, the original minor-prerelease block contains these distinct assignments:

```python
# Original 233: retained criterion
hold = [ver_info.major.num, ver_info.minor.num]
# Original 244: removed sibling
part = '{}a0'.format(ver_info.minor.num + 1)
# Original 254–255: removed sibling
part = '{}b0'.format(ver_info.minor.num + 1)
hold = [ver_info.major.num, part]
```

The other retained criterion and output evidence include:

```python
# Original 289: retained criterion
part = '{}b0'.format(ver_info.patch.num + 1)
# Original 290–292: retained output evidence
hold = [ver_info.major.num, ver_info.minor.num, part]
out = '.'.join(map(str, hold))
return out
```

These short extracts are explanatory selections. The **exact actual v3 text**, including its original coordinate markers and separate appended output-evidence section, is preserved in [actual_sent_v3.txt](../artifacts/code-elimination-worked-example/actual_sent_v3.txt). Do not substitute the cleaner extracts above for the original request. The complete original 39-statement function is [full_counterfactual.txt](../artifacts/code-elimination-worked-example/full_counterfactual.txt); its original full module is also archived alongside it.

## Actual view versus controlled legacy reconstruction

The legacy column below is an **offline counterfactual**: reconstruct `legacy_backward` at these exact same four criteria, retaining the historical support and dependency text. It was not sent to the model for this comparison. Its rewritten guards and removed return/output code reflect a different context policy. Fewer retained statements alone do not establish better tests.

| Measure | Full function at this state | Actually sent adaptive v3 | Legacy counterfactual at same state |
| --- | ---: | ---: | ---: |
| Original statement heads retained | 39 | **21** | 12 |
| Original-line coverage of the excerpt / adapter origins | 124 | 81 | 60 |
| Rendered source lines | 124 | 102 | 60 |
| Source tokens, local `o200k_base` | 1,099 | **909** | 668 |
| Active-user prompt tokens, same support/dependencies | 2,816 | **2,626** | 2,385 |
| Shared support tokens | 246 | 246 | 246 |
| Shared dependency-summary tokens | 1,417 | 1,417 | 1,417 |

Legacy text is AST-rewritten: its original-line metadata and rendered line count are not interchangeable with adaptive's verbatim line map. Use statement-origin evidence in its saved view JSON for original-statement counts. All figures are reproducible from the preserved `evidence.json` and views.

Actual adaptive deletion is **18/39 statement heads (46.2%)**, but source token reduction is **17.3%** and complete active-user content reduction is **6.7%**. The large retained docstring, unchanged support/dependencies and v3 marker/output-section overhead explain why code elimination and prompt savings differ. The real selected request reports **2,731 API input tokens**; this is a different measurement from the local source or active-user counts and includes API input beyond that one source component.

The earlier archived **39 → 13** illustration is a saved-slice reduction in `experiments.zip`, entries `experiments/flutils/slices/source_file_5/slice_0/slice_0.json` and `slice_3.json`; see [the legacy audit](legacy-comparison-audit.md). Its source spans and snapshot differ from this example. The reduced slice’s actual dispatch is unproven: only the original snapshot was matched exactly to the archived request log (line 1547). It demonstrates saved code removal, not verified reduced-prompt usage. It is not the same coverage state as this example, so 13 must not be placed beside 21 as a matched experimental result. At the precisely matched current criteria, the independently reconstructed controlled legacy view retains **12** original statement heads. No new claim about the archived run's generation or test validity is made here.

## Exact request and provenance

- Actual request: `ab583d2734c64c67b2cdd0073173bf85`.
- Original request-audit SHA256: `b05b019881a0ea7963e960bd469857a2cdcdae20488a268105b1329d73d7008a`.
- Request payload hash recorded by the sent-context audit: `55430e6b32d259751bcac078f2b55421da026c0fbf1a2ebc5da11cca2bc8d532`.
- Exact copied request audit: [actual-request-audit.json](../artifacts/code-elimination-worked-example/actual-request-audit.json).
- Exact active-user content: [actual-user-content.txt](../artifacts/code-elimination-worked-example/actual-user-content.txt).
- Source/checkpoint/runtime fingerprints, remaining criteria, all matching request IDs and local metrics: [evidence.json](../artifacts/code-elimination-worked-example/evidence.json).
- Artifact integrity manifest: [checksums.json](../artifacts/code-elimination-worked-example/checksums.json).
- Reproduction/selection implementation: [build_example.py](../artifacts/code-elimination-worked-example/build_example.py).

The source, checkpoint and audit checksums were verified; the reconstructed context occurs exactly in the recorded API input. Original artifacts remain untouched. This documentation task made zero API calls and did not create any v4 counterfactual or modify the active v4 experiment.
