# Retained-reference dependency opportunity: offline v4 audit

Frozen runtime `20bbfb6`; actual adaptive `sent_exact` contexts only, from the completed development v4 sent-context audit. No API calls or source modifications were used for the audit. New evidence lives in `artifacts/retained-dependency-v5-audit/` (`audit.py`, context rows, request rows and summary).

## Result: scope filtering does not help these contexts

There are 36 actual adaptive sent contexts and 59 requests. All source and **actually sent shared-support** line maps match original source text. All 325 existing dependency/missing-record entries have a surviving reference in those actual source/support scopes; none required the conservative dynamic/unresolved fallback. Consequently, filtering existing prefetch records removes nothing. This is not an artifact of using stale native-support metadata.

| Population | Contexts / requests | Dependency records before → after | Dependency tokens before → scope-filtered | Serialized input tokens before → scope-filtered | Representation-only compact JSON input |
| --- | --- | --- | --- | --- | --- |
| All adaptive | 36 / 59 | 170 → 170 | 28,499 → 28,499 | 196,189 → 196,189 | 189,689 |
| After initial context | 21 / 31 | 55 → 55 | 8,989 → 8,989 | 46,081 → 46,081 | 44,650 |
| codetiming | 5 / 11 | 0 → 0 | 1,410 → 1,410 | 22,263 → 22,263 | 21,515 |
| flutils | 10 / 16 | 120 → 120 | 18,805 → 18,805 | 86,757 → 86,757 | 82,633 |
| string-utils | 21 / 32 | 50 → 50 | 8,284 → 8,284 | 87,169 → 87,169 | 85,541 |

Missing-record diagnostics also contribute tokens, hence codetiming has dependency tokens with zero successfully resolved records. Complete serialized request-payload local tokens are 198,796 unchanged by filtering, versus 192,296 for representation-only compaction. The compact variant changes only JSON spaces, retains every record and changes no source statement. It saves 6,500 local serialized-input tokens (3.31%) across these requests; that is not evidence of semantic context elimination or improved model behavior. Backend API billing is not recalculated. Whole-string variant deltas are not additive component attributions.

References are reconstructed from the original AST using existing provider import/local binding rules. Explicit retained source lines and sent support lines decide retention. A record with unresolved provenance or dynamic namespace use is retained conservatively. Actual request audit hashes and exact active-context text are verified before changing only the active dependency-summary text in a counterfactual copy. Older history occurrences are unchanged. The audit does not claim a new lexical resolver is implemented, and does not tune against held-out outcomes.

## Concrete trace and correctness gap

For adaptive run `24ffc340911da223a66acd6c`, context 3, selected `is_credit_card@247`, the existing summary resolves `is_full_string` (reference line 269) and reports `Any` (line 247) as missing. Both survive scope filtering. But the source imports `from ._regex import *`; existing `provide()` only maps a literal `*` alias and never resolves the actually referenced `CREDIT_CARDS` binding. Thus pruning existing records cannot recover the most relevant omitted evidence.

The `_regex.py` `CREDIT_CARDS` assignment pairs card-type keys with regex expressions; flattening it into a bag of constants loses those associations. Similarly, `EMAIL_RE` depends on `EMAILS_RAW_STRING`, and flags such as `re.IGNORECASE` matter. A provider correctness fix should statically resolve referenced project-local wildcard bindings and preserve exact assignment expressions plus bounded local prerequisite assignments. It must not execute project imports, invent dynamic exports, or silently resolve re-export cycles.

This correctness fix should be common to all comparison arms and separately versioned; it is not an auxiliary-removal advantage for adaptive. First fix missing factual dependency evidence, then evaluate any compact representation independently. A full/CFG/legacy removal counterfactual was not added: zero removal in every observed adaptive context already supplies no positive evidence for this proposed filtering optimization, and additional arm reconstruction would not repair the missing wildcard bindings.
