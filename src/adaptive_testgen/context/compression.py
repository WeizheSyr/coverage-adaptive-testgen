"""Optional real LLMLingua-2 baseline; no model import/download on module import."""
from __future__ import annotations

import importlib
import importlib.metadata
import re
from dataclasses import asdict, dataclass
from hashlib import sha256
from time import perf_counter
from typing import Any, Protocol

from adaptive_testgen.schema import ContextView


class CompressorBackend(Protocol):
    def compress_prompt(self, context: str, **kwargs: Any) -> dict[str, Any]: ...


@dataclass(frozen=True)
class LLMLingua2Config:
    model_revision: str
    model_name: str = "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank"
    package_version: str = "0.2.2"
    rate: float = 0.5
    device: str = "cpu"
    local_files_only: bool = True
    force_tokens: tuple[str, ...] = ("\n",)
    max_batch_size: int = 8

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", self.model_revision):
            raise ValueError("model_revision must be an immutable 40-character commit SHA")
        if not 0 < self.rate <= 1:
            raise ValueError("rate must be in (0, 1]")
        if self.max_batch_size < 1:
            raise ValueError("max_batch_size must be positive")
        if not self.package_version:
            raise ValueError("An exact llmlingua package version is required")


class LLMLingua2Compressor:
    """Compress a full source view. Injected backends are labeled offline contracts.

    Loading is deferred to the first compress call; local-files-only defaults to true.
    Model/tokenizer/config all receive the same immutable revision and no remote code.
    """

    def __init__(self, config: LLMLingua2Config, compressor: CompressorBackend | None = None):
        self.config = config
        self.backend = compressor
        self.injected = compressor is not None
        self.versions: dict[str, str] = {}

    def _load(self) -> None:
        if self.backend is not None:
            return
        version = importlib.metadata.version("llmlingua")
        if version != self.config.package_version:
            raise RuntimeError(f"llmlingua version mismatch: expected {self.config.package_version}, got {version}")
        module = importlib.import_module("llmlingua")
        self.backend = module.PromptCompressor(
            model_name=self.config.model_name, device_map=self.config.device,
            use_llmlingua2=True,
            model_config={"revision": self.config.model_revision, "trust_remote_code": False,
                          "local_files_only": self.config.local_files_only},
            llmlingua2_config={"max_batch_size": self.config.max_batch_size},
        )
        for package in ("llmlingua", "torch", "transformers", "accelerate", "tiktoken", "nltk"):
            self.versions[package] = importlib.metadata.version(package)

    def compress(self, view: ContextView, *, cost_metadata: dict[str, Any] | None = None) -> ContextView:
        if view.strategy != "full":
            raise ValueError("Generic baseline requires a full context view, not prior CFG/dependency pruning")
        start = perf_counter()
        cold = self.backend is None
        self._load()
        loaded = perf_counter()
        assert self.backend is not None
        result = self.backend.compress_prompt(view.text, rate=self.config.rate,
                                              force_tokens=list(self.config.force_tokens))
        elapsed = perf_counter() - loaded
        text = result.get("compressed_prompt")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Compressor returned an empty or non-text prompt")
        tokens = {}
        for name in ("origin_tokens", "compressed_tokens"):
            value = result.get(name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"Compressor returned invalid {name}")
            tokens[name] = value
        provenance = {
            "method": "LLMLingua-2", "config": asdict(self.config),
            "backend": "injected_contract_test" if self.injected else "llmlingua.PromptCompressor",
            "package_versions": dict(self.versions), "cold_load": cold,
            "load_seconds": loaded - start, "compression_seconds": elapsed,
            "total_seconds": perf_counter() - start, "compressor_tokens": tokens,
            "input_text_sha256": sha256(view.text.encode()).hexdigest(),
            "output_text_sha256": sha256(text.encode()).hexdigest(),
            "cost_metadata": dict(cost_metadata or {}),
            "cost_scope": "caller-supplied local compute costs; generation tokens accounted separately",
            "upstream": "https://github.com/microsoft/LLMLingua",
        }
        # Token deletion cannot promise complete retained original lines or exact mapping.
        metadata = {**view.metadata, "compression": provenance,
                    "input_retained_lines": list(view.retained_lines),
                    "input_line_map": view.metadata.get("line_map"),
                    "line_map": None, "retained_line_mapping": "unavailable after token compression"}
        return ContextView(text, "llmlingua2", [], view.source_hash, None, metadata)


class SubprocessLLMLingua2Compressor:
    """File-based JSON bridge to an isolated Conda compressor interpreter."""

    def __init__(self, config: LLMLingua2Config, *, python: str, cache_dir: str,
                 timeout: float = 180, threads: int = 2):
        from pathlib import Path
        if not Path(python).is_file():
            raise ValueError('Compressor Python executable does not exist')
        if timeout <= 0 or threads < 1:
            raise ValueError('Invalid compressor runtime limits')
        if not config.local_files_only:
            raise ValueError('Subprocess compression is offline; prepare model cache separately')
        self.config = config
        self.python, self.cache_dir = str(Path(python).resolve()), str(Path(cache_dir).resolve())
        self.timeout, self.threads = timeout, threads

    def compress(self, view: ContextView, *, cost_metadata: dict[str, Any] | None = None) -> ContextView:
        import json
        import os
        import subprocess
        import tempfile
        from pathlib import Path
        if view.strategy != 'full':
            raise ValueError('Generic baseline requires a full context view')
        cache = Path(self.cache_dir)
        source_root = Path(__file__).resolve().parents[2]
        environment = {
            'PATH': os.defpath, 'PYTHONPATH': str(source_root),
            'HF_HOME': str(cache / 'hf'), 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
            'NLTK_DATA': str(cache / 'nltk'), 'TIKTOKEN_CACHE_DIR': str(cache / 'tiktoken'),
            'TOKENIZERS_PARALLELISM': 'false', 'OMP_NUM_THREADS': str(self.threads),
            'MKL_NUM_THREADS': str(self.threads), 'PYTHONHASHSEED': '0',
        }
        start = perf_counter()
        with tempfile.TemporaryDirectory(prefix='adaptive-compressor-') as temporary:
            input_path, output_path = Path(temporary) / 'input.json', Path(temporary) / 'output.json'
            input_path.write_text(json.dumps({'config': asdict(self.config), 'view': asdict(view),
                                             'cost_metadata': cost_metadata or {}}, allow_nan=False))
            process = subprocess.run(
                [self.python, '-c', 'from adaptive_testgen.context.compression import compressor_worker; compressor_worker()',
                 '--input', str(input_path), '--output', str(output_path)],
                env=environment, capture_output=True, text=True, timeout=self.timeout,
            )
            if process.returncode:
                raise RuntimeError(f'Compressor subprocess failed ({process.returncode}): {process.stderr[-8000:]}')
            result = ContextView(**json.loads(output_path.read_text()))
        if result.source_hash != view.source_hash:
            raise ValueError('Compressor worker source fingerprint mismatch')
        provenance = result.metadata['compression']
        if provenance['input_text_sha256'] != sha256(view.text.encode()).hexdigest():
            raise ValueError('Compressor worker prompt fingerprint mismatch')
        if provenance['output_text_sha256'] != sha256(result.text.encode()).hexdigest():
            raise ValueError('Compressor worker output fingerprint mismatch')
        provenance['bridge'] = {'python': self.python, 'cache_dir': self.cache_dir,
                                'threads': self.threads, 'subprocess_wall_seconds': perf_counter() - start,
                                'worker_source_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
                                'fresh_process_per_call': True}
        return result


def compressor_worker() -> None:
    """Internal subprocess entry point; trusted caller passes local JSON file paths."""
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text())
    config = LLMLingua2Config(**data['config'])
    result = LLMLingua2Compressor(config).compress(ContextView(**data['view']),
                                                 cost_metadata=data.get('cost_metadata'))
    Path(args.output).write_text(json.dumps(asdict(result), sort_keys=True, indent=2, allow_nan=False) + '\n')
