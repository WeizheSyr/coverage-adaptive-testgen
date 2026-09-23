# Real generic compression baseline

Added isolated subprocess LLMLingua-2 bridge and pinned BERT model preparation.
Model revision 5f0c82792b7ea14c6484e015b6a072009496b7f2; LLMLingua0.2.2,
Torch2.6.0 CPU, Transformers4.44.2 in adaptive-compressor Conda. Real offline
source compression 66->41 tokens, replicated by fresh adaptive-compressor-rebuild;
34 package inventories identical and pip check clean. Seven core bridge/contract
checks pass. Model/cache hashes and proof artifacts under artifacts/compressor/.
No API calls for local compression. Only full-source view can feed generic baseline.

Source targeting also rejects ambiguous duplicated qualified names rather than
silently choosing the last property/overload. Use qualname@original_line. Module
lookup supports src layouts. No semantic preservation claim for compressed prompts.
