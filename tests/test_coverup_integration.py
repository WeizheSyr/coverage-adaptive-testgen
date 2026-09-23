"""Opt-in real historical upstream + Bubblewrap + local fake broker; no API calls."""
import json
import os
from pathlib import Path

import pytest

from adaptive_testgen.baselines.coverup import CoverUpConfig, run_coverup
from adaptive_testgen.baselines.coverup_sandbox import sandbox_command
from adaptive_testgen.generation.models import ReplayModel
from adaptive_testgen.schema import ModelReply

PYTHON = os.environ.get('COVERUP_TEST_PYTHON', '/root/miniconda3/envs/adaptive-coverup/bin/python')
pytestmark = pytest.mark.skipif(os.environ.get('RUN_COVERUP_INTEGRATION') != '1',
                                reason='requires explicit isolated CoverUp environment and OS namespaces')


@pytest.fixture(scope='module', autouse=True)
def prepared_receipt():
    configured = os.environ.get('COVERUP_TEST_RECEIPT')
    receipt = (Path(configured).expanduser() if configured else
               Path(__file__).resolve().parents[1] / 'artifacts/baselines/coverup-historical/source-receipt.json')
    if not receipt.is_file():
        pytest.fail('CoverUp integration requires a prepared source receipt. Run scripts/prepare-coverup.py '
                    'or set COVERUP_TEST_RECEIPT to the absolute source-receipt.json path from the main checkout.',
                    pytrace=False)
    if configured and not receipt.is_absolute():
        pytest.fail('COVERUP_TEST_RECEIPT must be absolute for reliable cross-worktree tests.', pytrace=False)
    return str(receipt.resolve())


@pytest.fixture
def coverup_config(prepared_receipt):
    def configure(project, package, **kwargs):
        return CoverUpConfig(str(project), str(package), PYTHON,
                             source_receipt=prepared_receipt, **kwargs)
    return configure


@pytest.mark.asyncio
async def test_upstream_algorithm_fake_broker_tool_and_native_acceptance(tmp_path, coverup_config):
    project = tmp_path / 'project'
    package = project / 'demo'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('def choose(x):\n    if x:\n        return 1\n    return 0\n')
    output = tmp_path / 'run'
    tool = ModelReply('', tool_calls=[{'call_id': 'info-1', 'name': 'get_info', 'arguments': '{"name":"choose"}'}])
    code = '```python\nfrom demo import choose\ndef test_choose():\n    assert choose(True) == 1\n    assert choose(False) == 0\n```'
    replay = ReplayModel([tool, code])
    result = await run_coverup(coverup_config(project, package, passes=1), replay, output)
    assert result['completed'], (output / 'pass-1.stdout').read_text()
    assert result['generated_tests']
    assert len(replay.requests) == 2
    assert any(m.get('type') == 'function_call_output' for m in replay.requests[1]['messages'])
    assert result['track'] == 'upstream_coverup_transport_sandbox_adaptation'
    assert not (output / '.worker-config.json').exists()


def test_native_sandbox_hides_key_host_files_and_network(tmp_path, monkeypatch):
    project, tests = tmp_path / 'project', tmp_path / 'tests'
    project.mkdir()
    tests.mkdir()
    (project / 'sut.py').write_text('VALUE = 1\n')
    secret = tmp_path / 'host-secret'
    secret.write_text('private')
    monkeypatch.setenv('OPENAI_API_KEY', 'host-secret-key')
    (tests / 'test_security.py').write_text(
        'import os, socket\nfrom pathlib import Path\nimport sut\n'
        'def test_security():\n'
        '    assert "OPENAI_API_KEY" not in os.environ\n'
        f'    assert not Path({str(secret)!r}).exists()\n'
        '    assert sut.VALUE == 1\n'
        '    sock = socket.socket()\n    sock.settimeout(0.2)\n'
        '    try:\n        sock.connect(("1.1.1.1", 443))\n'
        '    except OSError:\n        pass\n'
        '    else:\n        raise AssertionError("network unexpectedly available")\n'
        '    finally:\n        sock.close()\n')
    output = tmp_path / 'coverage.json'
    args = [PYTHON, '-m', 'slipcover', '--source', str(project), '--branch', '--json', '--out', str(output),
            '-m', 'pytest', '--cleanslate', '-qq', str(tests)]
    result = sandbox_command(args, project_root=project, tests_dir=tests, python=PYTHON, check=True)
    assert result.returncode == 0
    raw = json.loads(output.read_text())
    assert any(data['executed_lines'] for data in raw['files'].values())
    with pytest.raises(ValueError):
        sandbox_command([PYTHON, '-c', 'print(1)'], project_root=project, tests_dir=tests, python=PYTHON)


@pytest.mark.asyncio
async def test_campaign_budget_refusal_stops_upstream_without_retry(tmp_path, coverup_config):
    from adaptive_testgen.runtime.budget import BudgetExhausted
    project = tmp_path / 'project'
    package = project / 'demo'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('def f():\n    return 1\n')
    class Exhausted:
        calls = 0
        async def generate(self, *args, **kwargs):
            self.calls += 1
            raise BudgetExhausted('offline budget gate')
    model = Exhausted()
    result = await run_coverup(coverup_config(project, package, passes=3), model, tmp_path / 'run')
    assert not result['completed']
    assert model.calls == 1
    assert len(result['passes']) == 1
    assert result['passes'][0]['returncode'] == 75


@pytest.mark.asyncio
async def test_native_failed_candidate_repair_preserves_assistant_history(tmp_path, coverup_config):
    project = tmp_path / 'project'
    package = project / 'demo'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('def f():\n    return 7\n')
    bad = '```python\nfrom demo import f\ndef test_f():\n    assert f() == 0\n```'
    good = '```python\nfrom demo import f\ndef test_f():\n    assert f() == 7\n```'
    replay = ReplayModel([bad, good])
    result = await run_coverup(coverup_config(project, package, passes=1), replay, tmp_path / 'run')
    assert result['completed']
    assert result['generated_tests']
    assert len(replay.requests) == 2
    assert any(m.get('role') == 'assistant' and m.get('content') == bad for m in replay.requests[1]['messages'])
    assert result['worker_stop_cause'] is None
