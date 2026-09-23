import pytest

from adaptive_testgen.context import LLMLingua2Compressor, LLMLingua2Config, build_context


class RecordingCompressor:
    def __init__(self):
        self.calls = []

    def compress_prompt(self, context, **kwargs):
        self.calls.append((context, kwargs))
        return {"compressed_prompt": "def f(x): return x", "origin_tokens": 20,
                "compressed_tokens": 8}


def test_real_baseline_contract_and_provenance_without_model_download():
    backend = RecordingCompressor()
    config = LLMLingua2Config(model_revision="a" * 40, rate=0.4)
    view = build_context("def f(x):\n    return x\n", "f", set(), "full")
    result = LLMLingua2Compressor(config, backend).compress(
        view, cost_metadata={"compute_usd": 0.01, "basis": "measured-local"})
    assert backend.calls == [(view.text, {"rate": 0.4, "force_tokens": ["\n"]})]
    assert result.strategy == "llmlingua2"
    assert result.source_hash == view.source_hash
    assert result.retained_lines == []
    assert result.metadata["line_map"] is None
    record = result.metadata["compression"]
    assert record["backend"] == "injected_contract_test"
    assert record["config"]["model_revision"] == "a" * 40
    assert record["compressor_tokens"] == {"origin_tokens": 20, "compressed_tokens": 8}
    assert record["total_seconds"] >= record["compression_seconds"] >= 0
    assert record["cost_metadata"]["compute_usd"] == 0.01


@pytest.mark.parametrize("kwargs", [{"model_revision": "main"},
                                    {"model_revision": "a" * 40, "rate": 0},
                                    {"model_revision": "a" * 40, "rate": 1.1}])
def test_rejects_unfrozen_or_invalid_config(kwargs):
    with pytest.raises(ValueError):
        LLMLingua2Config(**kwargs)


def test_does_not_pass_off_pruning_as_generic_compression():
    compressor = LLMLingua2Compressor(LLMLingua2Config("a" * 40), RecordingCompressor())
    view = build_context("def f(x):\n    return x\n", "f", set(), "cfg")
    with pytest.raises(ValueError, match="full context"):
        compressor.compress(view)


def test_subprocess_bridge_isolated_environment_and_integrity(tmp_path, monkeypatch):
    import json
    import subprocess
    import sys
    from hashlib import sha256
    from pathlib import Path

    from adaptive_testgen.context.compression import SubprocessLLMLingua2Compressor

    monkeypatch.setenv('OPENAI_API_KEY', 'must-not-reach-compressor')
    view = build_context('def f(x):\n    return x\n', 'f', set(), 'full')
    seen = {}

    def run(command, **kwargs):
        seen.update(kwargs)
        data = json.loads(Path(command[command.index('--input') + 1]).read_text())
        output = data['view']
        output['strategy'] = 'llmlingua2'
        output['metadata']['compression'] = {
            'input_text_sha256': sha256(view.text.encode()).hexdigest(),
            'output_text_sha256': sha256(view.text.encode()).hexdigest(),
        }
        Path(command[command.index('--output') + 1]).write_text(json.dumps(output))
        return subprocess.CompletedProcess(command, 0, '', '')

    monkeypatch.setattr(subprocess, 'run', run)
    bridge = SubprocessLLMLingua2Compressor(LLMLingua2Config('a' * 40),
                                           python=sys.executable, cache_dir=str(tmp_path))
    result = bridge.compress(view)
    assert 'OPENAI_API_KEY' not in seen['env']
    assert seen['env']['HF_HUB_OFFLINE'] == '1'
    assert seen['timeout'] == 180
    assert result.metadata['compression']['bridge']['fresh_process_per_call']


def test_subprocess_rejects_online_or_missing_interpreter(tmp_path):
    import sys

    from adaptive_testgen.context.compression import SubprocessLLMLingua2Compressor

    with pytest.raises(ValueError, match='offline'):
        SubprocessLLMLingua2Compressor(LLMLingua2Config('a' * 40, local_files_only=False),
                                      python=sys.executable, cache_dir=str(tmp_path))
    with pytest.raises(ValueError, match='does not exist'):
        SubprocessLLMLingua2Compressor(LLMLingua2Config('a' * 40),
                                      python=str(tmp_path / 'missing'), cache_dir=str(tmp_path))
