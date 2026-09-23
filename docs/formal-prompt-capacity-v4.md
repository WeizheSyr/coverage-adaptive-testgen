# Fixed formal sample: initial prompt capacity

All **96 initial prompts** (24 selected modules × full/CFG/legacy backward/adaptive) construct successfully and fit the proposed limits. This is an offline readiness check, not generation performance or confirmation that later requests will fit.

The largest input reservation bound is **55,253 tokens**; including the 2,048-token output reservation gives **57,301**, below both the proposed 125,000 per-run token ceiling and 200,000 TPM capacity. Its conservative price reservation is **USD0.007930625**, below USD0.15. No selected module was dropped or replaced.

## Exact construction and provenance

Artifacts: `artifacts/formal-prompt-capacity-v4/audit.py` and `results.json`. The latter preserves every payload, constructed context, component measurement, pass/failure flag, original source identity, selected-manifest and canonical-preflight hashes, and the frozen engine path/hash.

Construction imports the frozen `20bbfb6` worktree using its `PYTHONPATH`, creates `GenerationRun` with `ReplayModel([])`, and calls only `prompt(Coverage.from_dict(canonical_empty_coverage))`. It does not call `run`, `generate`, imports of selected SUTs, environment setup, or any model client. Canonical empty coverage comes from `artifacts/formal-canonical-preflight-v4/results.json`, whose 24 passing records and selection hash were verified. The selected SUT interpreter paths enter configurations without being executed here.

All arms use `shared_full`, reset history, and prefetch dependencies. Each exact prospective Responses payload contains `model=gpt-6-luna`, the constructed system/user input, `store=false`, `reasoning.effort=none`, `max_output_tokens=2048`, and `temperature=0`; no tools are supplied for prefetch. Payload formatting matches frozen `models.generate`.

For all 24 modules, the four initial payloads are identical. All 96 select module scope at empty coverage, as expected from the cold-start policy. This does not predict later contexts or reduction opportunity.

## Capacity measurements

Reservation input bound is `len(json.dumps(payload, ensure_ascii=False).encode()) + 512`; total reserved tokens add 2,048 output tokens. Each request was checked against input ≤272,000, total ≤200,000 TPM, total ≤125,000 per-run tokens, and cost ≤USD0.15. All four checks pass for every row.

| Largest modules | Input byte-based bound | Total reservation | Local o200k_base payload tokens |
|---|---:|---:|---:|
| typesystem.json_schema | 55,253 | 57,301 | 15,393 |
| thonny.roughparse | 51,644 | 53,692 | 14,649 |
| docstring_parser.numpydoc | 25,661 | 27,709 | 7,459 |
| tornado.util | 25,297 | 27,345 | 6,664 |
| tornado.log | 20,817 | 22,865 | 5,421 |
| tqdm.contrib.logging | 13,781 | 15,829 | 4,007 |

Local complete-payload estimates range from 350 to 15,393 tokens. They are neither reservation bounds nor provider-reported usage. Component estimates are measured separately and should not be summed as an exact serialized-payload count because framing, JSON escaping and token boundaries differ.

For `typesystem.json_schema`, dependencies are the largest component: 26,123 bytes / 7,767 local tokens versus source 20,777 bytes / 4,337 local tokens. Compact coverage targets add 3,196 bytes / 1,439 local tokens. For `thonny.roughparse`, source dominates: 33,753 bytes / 8,141 local tokens; dependencies add 9,888 bytes / 3,439 local tokens, and targets 3,865 bytes / 1,744 local tokens. System text is 514 bytes / 95 local tokens in all rows. Initial module-scope support text is empty.

The canonical ledger price snapshot was read without mutation: input USD0.10/million, cache-write USD0.125/million, output USD0.50/million. As in the runtime, reservation uses the larger input/cache-write rate, plus the full output bound. It is not an actual charge and assumes no cache discount.

## Limits of this check

The proposed per-run token budget is cumulative. Passing the first reservation does not guarantee room for all subsequent requests, repairs, history, or final-generation steps. For the largest module, the first reservation leaves 67,699 of 125,000 reserved-token headroom before settlement; actual settled usage may differ substantially. The TPM check establishes individual-request capacity, not absence of scheduling delays under concurrency.

This audit does not predict provider refusals, candidate validity, coverage gains, source deletion, latency, or final campaign cost. It adds no API spending and does not allocate USD0.15 per run or change the canonical cumulative USD200 authorization. The sample and method still require their explicit final experimental decisions.
