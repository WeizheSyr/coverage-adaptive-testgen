"""No API: deterministic FIFO ordering, cancellation, and frozen launch validation."""
import asyncio
import importlib.util
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('fair_batch', Path(__file__).parents[1] / 'scripts/run-fair-batch.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ControlledLimiter:
    max_rate = 200000

    def __init__(self):
        self.calls = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def acquire(self, amount=1):
        self.calls.append(amount)
        if amount == 50000:
            self.entered.set()
            await self.release.wait()


async def test_large_waiter_prevents_small_requests_bypassing():
    raw = ControlledLimiter()
    limiter = module.FIFOLimiter(raw)
    big = asyncio.create_task(limiter.acquire(50000))
    await raw.entered.wait()
    small = [asyncio.create_task(limiter.acquire(n)) for n in (1, 2, 3)]
    await asyncio.sleep(0)
    assert raw.calls == [50000]
    raw.release.set()
    await asyncio.gather(big, *small)
    assert raw.calls == [50000, 1, 2, 3]
    assert limiter.max_rate == 200000


async def test_cancelled_owner_releases_lock_and_cancelled_waiter_is_removed():
    raw = ControlledLimiter()
    limiter = module.FIFOLimiter(raw)
    big = asyncio.create_task(limiter.acquire(50000))
    await raw.entered.wait()
    abandoned = asyncio.create_task(limiter.acquire(1))
    survivor = asyncio.create_task(limiter.acquire(2))
    await asyncio.sleep(0)
    abandoned.cancel()
    big.cancel()
    for task in (abandoned, big):
        with pytest.raises(asyncio.CancelledError):
            await task
    await asyncio.wait_for(survivor, 1)
    assert raw.calls == [50000, 2]


async def test_subclass_preserves_original_identity_and_one_shared_limiter():
    class Original:
        def __init__(self, value):
            self.value = value
            self.tpm = ControlledLimiter()
    fair = module.fair_model_class(Original)
    shared_model = fair('shared')
    assert isinstance(shared_model, Original) and shared_model.value == 'shared'
    first = shared_model.tpm
    await shared_model.tpm.acquire(1)
    await shared_model.tpm.acquire(2)
    assert shared_model.tpm is first and first._limiter.calls == [1, 2]


def test_runtime_validation_rejects_dirty_wrong_sha_and_relative_paths(tmp_path):
    root = tmp_path / 'runtime'
    root.mkdir()
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    path = root / 'src/adaptive_testgen/cli.py'
    path.parent.mkdir(parents=True)
    path.write_text('pass\n')
    subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(root), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'fixture'], check=True)
    sha = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    assert module.validate_runtime(root, sha) == root
    with pytest.raises(ValueError):
        module.validate_runtime(root, '0' * 40)
    with pytest.raises(ValueError):
        module.validate_runtime(Path('relative'), sha)
    path.write_text('changed\n')
    with pytest.raises(ValueError):
        module.validate_runtime(root, sha)


def test_launcher_imports_clean_frozen_cli_delegates_args_and_writes_external_receipt(tmp_path):
    import json
    import sys
    root = tmp_path / 'runtime'
    package = root / 'src/adaptive_testgen'
    (package / 'generation').mkdir(parents=True)
    (package / '__init__.py').write_text('')
    (package / 'generation/__init__.py').write_text('')
    (package / 'generation/models.py').write_text(
        'class OpenAIResponsesModel:\n'
        '    def __init__(self):\n'
        '        self.tpm = type("Limiter", (), {"max_rate": 200000})()\n')
    (package / 'cli.py').write_text(
        'import json, sys\n'
        'from adaptive_testgen.generation.models import OpenAIResponsesModel\n'
        'from adaptive_testgen.generation.models import OpenAIResponsesModel as Original\n'
        'def main():\n'
        '    model=OpenAIResponsesModel()\n'
        '    print(json.dumps({"args":sys.argv[1:], "is_original":isinstance(model,Original),'
        '"rate":model.tpm.max_rate,"wrapped":type(model.tpm).__name__}))\n')
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(root), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'fixture'], check=True)
    sha = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    receipt = tmp_path / 'receipt.json'
    command = [sys.executable, str(Path(module.__file__).resolve()), '--runtime', str(root),
               '--expected-commit', sha, '--receipt', str(receipt), '--', 'batch', 'config.json',
               '--output', 'existing-output', '--concurrency', '4']
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    output = json.loads(result.stdout)
    assert output['args'] == command[command.index('--') + 1:]
    assert output['is_original'] and output['wrapped'] == 'FIFOLimiter' and output['rate'] == 200000
    proof = json.loads(receipt.read_text())
    assert proof['runtime_commit'] == sha and proof['cli_args'] == output['args']
    assert proof['launcher_sha256'] == module.sha256(Path(module.__file__).read_bytes()).hexdigest()
    assert subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain'], text=True) == ''
    duplicate = subprocess.run(command, capture_output=True, text=True)
    assert duplicate.returncode != 0 and not duplicate.stdout


async def test_actual_model_subclass_preserves_payload_and_shared_ledger(tmp_path, monkeypatch):
    import json

    import httpx

    from adaptive_testgen.generation.models import OpenAIResponsesModel
    from adaptive_testgen.runtime.budget import BudgetLedger

    monkeypatch.setenv('OPENAI_API_KEY', 'offline-fake-key')
    captured = []

    def respond(request):
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={'output': [{'content': [{'type': 'output_text', 'text': 'OK'}]}],
                                       'usage': {'input_tokens': 12, 'output_tokens': 3}})

    ledger = BudgetLedger(tmp_path / 'ledger.json', 1)
    fair = module.fair_model_class(OpenAIResponsesModel)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        shared = fair(ledger, tmp_path / 'calls', client=client, concurrency=4)
        assert isinstance(shared, OpenAIResponsesModel)
        assert shared.tpm.max_rate == 200000
        replies = await asyncio.gather(*(shared.generate([{'role': 'user', 'content': str(i)}],
                                                        run_id=f'run-{i}') for i in range(4)))
    assert all(reply.text == 'OK' for reply in replies)
    assert len(captured) == 4
    for payload in captured:
        assert payload == {'model': 'gpt-6-luna', 'input': payload['input'], 'store': False,
                           'reasoning': {'effort': 'none'}, 'max_output_tokens': 2048, 'temperature': 0}
    snapshot = ledger.snapshot()
    assert snapshot['totals']['calls'] == 4 and snapshot['totals']['unknown_calls'] == 0
    assert {row['run_id'] for row in snapshot['requests'].values()} == {f'run-{i}' for i in range(4)}
    assert all(row['status'] == 'completed' for row in snapshot['requests'].values())
    assert all('offline-fake-key' not in p.read_text() for p in (tmp_path / 'calls').glob('*.json'))
