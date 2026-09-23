#!/usr/bin/env python
"""Download the pinned optional model/cache or verify real offline source compression.

Run inside Conda adaptive-compressor for download, core Conda for --verify.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
MODEL = 'microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank'
REVISION = '5f0c82792b7ea14c6484e015b6a072009496b7f2'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=ROOT / 'artifacts/compressor')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--python', default=sys.executable, help='Isolated compressor Python used by --verify')
    parser.add_argument('--proof', type=Path)
    args = parser.parse_args()
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    os.environ['HF_HOME'] = str(cache / 'hf')
    os.environ['NLTK_DATA'] = str(cache / 'nltk')
    os.environ['TIKTOKEN_CACHE_DIR'] = str(cache / 'tiktoken')
    if not args.verify:
        import nltk
        import tiktoken
        from huggingface_hub import snapshot_download
        path = snapshot_download(MODEL, revision=REVISION, cache_dir=str(cache / 'hf/hub'),
                                 allow_patterns=['*.json', '*.safetensors', 'vocab.txt', 'README.md'])
        for resource in ('punkt', 'punkt_tab'):
            if not nltk.download(resource, download_dir=str(cache / 'nltk'), quiet=False):
                raise RuntimeError(f'NLTK download failed: {resource}')
        tiktoken.encoding_for_model('gpt-3.5-turbo')
        manifest = {'model': MODEL, 'revision': REVISION, 'files': {
            str(p.relative_to(cache)): {'sha256': sha256(p.read_bytes()).hexdigest(), 'bytes': p.stat().st_size}
            for p in sorted(Path(path).rglob('*')) if p.is_file()}}
        (cache / 'model-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(json.dumps({'model': MODEL, 'revision': REVISION, 'snapshot': path, 'manifest': str(cache / 'model-manifest.json')}))
    else:
        from adaptive_testgen.context import build_context
        from adaptive_testgen.context.compression import (
            LLMLingua2Config,
            SubprocessLLMLingua2Compressor,
        )
        source = '''def classify_balance(balance, limit=100):
    """Return the account category after validating its numeric balance."""
    if balance < 0:
        raise ValueError("Balance must be non-negative")
    if balance == 0:
        return "empty"
    if balance < limit:
        return "ordinary"
    return "high"
'''
        view = build_context(source, 'classify_balance', set(), 'full', path='account.py')
        compressor = SubprocessLLMLingua2Compressor(LLMLingua2Config(REVISION), python=args.python,
                                                    cache_dir=str(cache), timeout=240)
        compressed = compressor.compress(view, cost_metadata={'api_calls': 0, 'compute_cost_usd': None})
        counts = compressed.metadata['compression']['compressor_tokens']
        if not 0 < counts['compressed_tokens'] < counts['origin_tokens']:
            raise RuntimeError(f'Real compression did not reduce this fixture: {counts}')
        proof = args.proof or cache / 'proof.json'
        if proof.exists():
            raise FileExistsError(f'Preserve existing proof; select a new --proof path: {proof}')
        proof.write_text(json.dumps({'input': asdict(view), 'output': asdict(compressed),
                                     'verification': 'real local LLMLingua-2; no generation API; source unchanged'},
                                    indent=2, sort_keys=True) + '\n')
        print(json.dumps({'proof': str(proof), 'tokens': counts,
                          'bridge': compressed.metadata['compression']['bridge']}))


if __name__ == '__main__':
    main()
