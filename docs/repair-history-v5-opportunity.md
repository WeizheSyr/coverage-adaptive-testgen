# V5 hypothesis audit: compact repair history

**Do not add a latest-pair-only repair policy on this evidence.** For adaptive, it would change only 4 of 59 V4 requests and remove 1.336% of locally encoded complete-payload tokens, while losing earlier useful execution evidence in several cases. Full would save slightly more (1.481%). The much larger CFG opportunity does not establish a benefit for the adaptive/full primary comparison.

This is an offline hypothesis audit of all **249 actual V4 development request payloads**, including unknown-usage requests. No held-out data, implementation changes, SUT execution, API calls or billing claims are involved. Artifacts are `artifacts/repair-history-v5-audit/{audit.py,results.json}`; each request preserves identity/hash, proposed input, component accounting and lost/repeated lexical error lines.

## Exact counterfactual

All 249 inputs have one system message, one current source/context prompt, then zero or more assistant-candidate/user-feedback pairs. No tool-call sequence is present. The counterfactual keeps the original system and current prompt byte-for-byte, followed by the latest exact assistant/feedback pair; older pairs are removed. All other request fields remain fixed. Where the latest pair concerns formatting or no gain rather than an execution failure, its exact feedback remains: the audit does not silently replace feedback with an inferred failure summary.

This construction uses `o200k_base` on complete serialized payloads. History-component estimates come from the exact sent-context audit. Component token counts and complete-payload counts have different serialization boundaries and should not be added as an exact decomposition. These are local counterfactual savings, not actual API usage, cost, or predicted request counts.

| Arm | Actual requests | Requests changed | History component tokens | Complete payload before / after | Local pooled reduction |
|---|---:|---:|---:|---:|---:|
| Adaptive | 59 | 4 | 26,239 | 198,780 / 196,125 | 1.336% |
| Full | 52 | 5 | 22,967 | 210,672 / 207,551 | 1.481% |
| CFG | 78 | 11 | 69,657 | 299,789 / 268,536 | 10.425% |
| Legacy backward | 60 | 3 | 27,059 | 222,012 / 220,082 | 0.869% |

Most history overhead belongs to the latest pair, which this proposal deliberately retains. It cannot reclaim the whole history component. Since source, dependencies and current prompt are fixed, every saving here belongs to repair-history management, not source-code elimination.

## Repetition and lost evidence

Exact lexical error/assertion lines repeat across earlier feedback in 3 adaptive, 1 full, 6 CFG and 2 legacy request payloads. These are request-level counts; the same repair chain may occur in several requests. They are not independent failures or semantic classifications. Earlier lexical lines absent from the retained latest feedback occur in 4 adaptive, 1 full, 11 CFG and 2 legacy requests. Changed test names alone can create lexical differences; the concrete examples below establish which losses carry substantive oracle information.

- Adaptive validation run `350d756a72c14cea572e0bf7`, request ordinal 4 (`52565e33959449dca1662b9298cc8ecc`): both prior and latest feedback report `is_credit_card('4111111111111112')` returning `True` against a `False` assertion. The dropped unique line is primarily the earlier test's name. This is a redundancy case, saving 331 local tokens.
- Adaptive validation run `c46944b28b9723be5cbd40f6`, ordinal 3 (`701f6218615549cfadeb78182ba9fa90`): older feedback establishes `is_credit_card('4111111111111112') == True`; latest feedback instead establishes that `'not-a-card'` and `'1234567890123456'` return `False`. Keeping only the latest pair loses the first observation. At ordinal 4 (`fad2c056eb9b487ead48a2e1e2229352`), the latest candidate again incorrectly expects `False` for `'4111111111111112'`; trimming now discards the two negative observations. Savings are 331 and 781 tokens respectively. This is oscillating incorrect assertions despite existing history, not evidence that deleting history will fix them.
- Adaptive codetiming run `62349eb9c5b6baff2a4d76b3`, ordinal 2 (`b7d0a5d31d1a4a569fd783655332e987`): older feedback includes standard-deviation `Obtained: 2.0816659994661326` versus `Expected: 2.0 ± 2.0e-06`. Latest feedback concerns `Timers(initial=7.0)` raising a constructor/item-assignment `TypeError`. The retained pair loses the numerical correction while preserving the constructor failure. Removing the older pair saves 1,212 tokens.

The four adaptive reductions total 2,655 local tokens. None of these observations establishes that the model would reuse or forget an oracle under a new policy; only the information removed is directly observable.

## Optional future alternative

A bounded cumulative failure-facts record could retain earlier exact failing expressions, observed values and exception types alongside the latest candidate/feedback, with request provenance and deterministic deduplication. For example, both positive and negative credit-card observations should survive a change of failing candidate. Facts should remain observed behavior of specific inputs, not unverified generalized requirements.

This requires a separately frozen extraction and truncation rule, explicit handling of fixture/state dependence, invalid/contradictory observations, and a token cap. An LLM-generated summary would add its own cost and reliability problem. Even deterministic traceback extraction can confuse expected and actual values or lose parameter bindings; the simple lexical scanner in this audit is diagnostic evidence, not a production fact extractor.

Recommendation: keep the planned wildcard fix isolated. Treat compact repair history as a possible later controlled common-arm experiment only if a bounded evidence-preserving policy is justified and tested. The current adaptive savings ceiling is small, earlier oracle loss is concrete, and the full baseline has comparable savings. This audit provides no basis for promising better cold-start efficiency or changing the source-elimination claim.
