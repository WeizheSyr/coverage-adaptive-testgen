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
