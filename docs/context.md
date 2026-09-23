# Original-source context contract

`build_context(source, qualname, missing, strategy, path=...)` returns a ContextView.
Qualified names select functions or class methods (e.g. `C.method`). The SHA-256
identifies the entire original file. `retained_lines` and `metadata.line_map` use
original 1-based coordinates; omission markers map to null. Views are prompt-only
excerpts, not executable slices. Every call analyzes the supplied immutable original.
Supply `path` to reject cross-file targets; without it the caller must scope targets.
Unknown target names raise ValueError. Unresolved coordinates trigger full fallback.
Branch criteria seed the decision statement plus an in-scope positive destination.

Strategies:

- `full`: complete selected source, including decorators.
- `cfg`: statement CFG with if, while, for, break, continue, return and raise. For
  each target compute ancestors and descendants independently and take their union;
  never traverse an undirected predecessor/successor closure. No path feasibility or
  expression-level short-circuit model; all multiline predicates remain intact.
- `dependency`: conservative backward may-dependence closure. All definitions of
  each read name are potential reaching definitions, irrespective of ordering or
  path. Control ancestors are included. Calls, heap accesses, returns, raises,
  break/continue and their dependencies are retained as effect/observation roots.
  This is a traditional static-dependence baseline approximation, not PathSlice,
  minimal slicing or a proof of semantic equivalence. Conservative heap effects and
  flow-insensitive definitions intentionally limit reduction rather than omit aliases.

Try/finally, with, async, decorators, match, comprehensions, nested definitions and
multiple statements per source line explicitly fall back to the full target with a
recorded reason. Module/class scopes use full fallback; individual undecorated class
methods are supported. Unsupported analysis never changes executable project files.
Empty remaining targets return the full reference view; termination is caller-owned.

`StaticDependencyProvider(root)` confines resolution to project-local .py files.
`lookup(module, symbol)` returns original source, file hash, source position and a
deterministic AST **extractive summary**: signature, return expressions, raises,
constants and state-write expressions. These are syntax facts, not inferred contracts
or LLM summaries. `provide(module, qualname, mode, queries)` supports prefetch of
statically referenced local/imported symbols, demand-only explicit `(module, symbol)`
queries, or their hybrid union. Missing files/symbols are reported, never fabricated.
It does not import modules, follow runtime dispatch or resolve installed libraries.
Prefetch is one hop; summaries do not recursively expand every dependency. Imported
aliases and relative imports are supported; dynamic attributes/imports may be absent.
Source excerpts remain in `.records` for audit and demand responses. `.text` renders
summary fields and missing-resolution records without full source. Callers must count
actual prompt tokens, including source returned by demand queries.

## Import and construction support

`metadata.support_context` contains original module imports/assignments and enclosing
class headers, class assignments, constructors (`__init__`, `__new__`). Include it
before the selected view in generation prompts; `support_line_map` records its
original coordinates. This avoids hiding construction requirements for class methods.
It is still an excerpt, not an executable synthetic module. Dynamic class factories,
base-class internals and import-time mutation require dependency lookup/full source.
Exit branch destinations at zero or negative coordinates retain the source predicate
and are marked `destination_kind=exit`, without inventing physical source lines.
The CFG models explicit return/raise/break/continue; implicit exception paths and
short-circuit expression arcs are not distinct CFG nodes.

## Generic learned compression baseline (optional)

`LLMLingua2Compressor(LLMLingua2Config(model_revision=FULL_COMMIT_SHA)).compress(full_view)`
uses Microsoft's actual LLMLingua-2 token-classification compressor. This is separate
from CFG pruning and requires a `full` input view; support/import context remains
unchanged across variants. No whitespace/token-count proxy is substituted. Injected
compressors are only offline contract tests and are explicitly labeled in provenance.

Configuration freezes model ID, immutable 40-character revision, exact llmlingua
version (default 0.2.2), requested retained rate, device, forced newline preservation,
and batch size. Loading is lazy and defaults to local files only, with remote code
execution disabled. Missing dependencies/weights or invalid outputs fail explicitly.
Install llmlingua in an explicitly selected Conda environment and lock its transitive
Torch/Transformers/Accelerate/tiktoken/nltk dependencies before real experiments.

The adapter records initialization/compression/total seconds, cold/warm loading,
installed package versions, input/output hashes, compressor token counts and optional
caller `cost_metadata`. Compressor token counts are not provider usage and must not
be charged as generation API tokens. CPU/GPU compute expense is caller-supplied;
wall time must include model loading according to the frozen cold/warm protocol.
Compression destroys exact line mapping, so output retained lines are empty and
line_map is null; original input lines/maps remain separately recorded. Generated
tests still execute on the immutable original source.

Investigation on 2026-09-23: Microsoft BERT-base MeetingBank model tree reports
713 MB total (709 MB weights), versus 2.25 GB (2.24 GB weights) for XLM-R-large.
Prefer BERT CPU for the first real local validation, then evaluate quality/cost rather
than assume equivalence to the larger model. No weights were downloaded for the
contract tests. Model sizes and APIs checked against official sources:

- https://huggingface.co/microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank/tree/main
- https://huggingface.co/microsoft/llmlingua-2-xlm-roberta-large-meetingbank/tree/main
- https://github.com/microsoft/LLMLingua/blob/main/llmlingua/prompt_compressor.py
- https://github.com/microsoft/LLMLingua/blob/main/setup.py

## Verified separate Conda runtime

The production bridge is `SubprocessLLMLingua2Compressor(config, python=..., cache_dir=...,
timeout=180, threads=2)` from `adaptive_testgen.context.compression`. Runtime interpreter
and cache paths are separate from the model algorithm configuration. Core imports
never load Torch/Transformers. Input/output use temporary JSON files with source,
input-prompt and output-prompt SHA-256 verification. The worker receives a minimal
environment without inherited API keys, explicit local model/tokenizer caches,
Hugging Face offline flags, and two CPU threads by default. Each call is a fresh
process, so bridge wall time includes Python startup and model loading; this cold
loading behavior must remain the same across compared runs.

Use `scripts/prepare-compressor.py` once in the optional Conda environment to download
the fixed checkpoint and tokenizer resources. Verify with `--verify --python PATH` from
the core Conda environment. Exact linux-64 Conda and pip locks, including compatible
Transformers 4.44.2 and CPU Torch 2.6.0+cpu, are under `env-locks/compressor/`.

2026-09-23 real local validation: checkpoint
`5f0c82792b7ea14c6484e015b6a072009496b7f2`, LLMLingua 0.2.2, BERT CPU,
requested rate 0.5. The source fixture compressed from 66 to 41 tokenizer tokens;
the target rate is approximate. Fresh-process wall time was 2.57 s. A clean Conda
reconstruction from the locks produced the same 66→41 result in 2.42 s; 34 installed
package versions matched exactly and both `pip check` runs passed. These are local
compression smoke results, not unit-test-generation performance results. Evidence:
`artifacts/compressor/proof-v1.json`, `proof-rebuild-v1.json`,
`model-manifest.json`, `reconstruction-validation.json`. No generation API calls.
