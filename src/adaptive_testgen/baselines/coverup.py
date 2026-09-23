"""Run original historical algorithm with disclosed broker/sandbox adaptation."""
from __future__ import annotations

import asyncio
import hmac
import json
import math
import os
import secrets
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from adaptive_testgen.baselines.coverup_transport import chat_response, responses_input
from adaptive_testgen.generation.models import Model, OpenAIResponsesModel
from adaptive_testgen.runtime.budget import BudgetExhausted
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import stable_hash

UPSTREAM_COMMIT = '130238ebedff38c7671a4a7d47fbea942f13b527'


@dataclass(frozen=True)
class CoverUpConfig:
    project_root: str
    source_dir: str
    python: str
    module_files: tuple[str, ...] = ()
    source_receipt: str | None = None
    repeat: int = 0
    passes: int = 3
    timeout: float = 600
    max_concurrency: int = 1
    max_usd: float = 0.15
    max_calls: int = 20
    max_tokens: int = 200000

    def validate(self) -> None:
        root = Path(self.project_root).resolve()
        source = Path(self.source_dir).resolve()
        if not root.is_dir() or not source.is_relative_to(root) or not source.is_dir():
            raise ValueError('CoverUp source must be inside a prepared project directory')
        if min(self.max_usd, self.max_calls, self.max_tokens) <= 0 or self.max_usd > 200:
            raise ValueError('Invalid per-run CoverUp budget')
        if not Path(self.python).is_file() or self.passes < 1 or self.max_concurrency < 1 or self.timeout <= 0:
            raise ValueError('Invalid CoverUp environment or bounds')
        for file in self.module_files:
            if not (root / file).resolve().is_relative_to(root) or not (root / file).is_file():
                raise ValueError('Invalid CoverUp module path')
        if any(p.is_symlink() for p in root.rglob('*')):
            raise ValueError('Prepared CoverUp project must not contain symlinks')


def live_broker_model(campaign: Path, audit_dir: Path) -> OpenAIResponsesModel:
    """Use the canonical campaign loader; never create a second paid ledger."""
    from adaptive_testgen.runtime.campaign import load_campaign
    ledger = load_campaign(campaign.resolve())
    return OpenAIResponsesModel(ledger, audit_dir, concurrency=1)


class Broker:
    def __init__(self, model: Model, run_id: str, *, deadline: float | None = None):
        if deadline is not None and not math.isfinite(deadline):
            raise ValueError("Broker deadline must be finite")
        self.deadline = deadline
        self.model, self.run_id = model, run_id
        self.token = secrets.token_hex(24)
        self.server: ThreadingHTTPServer | None = None
        self.thread: threading.Thread | None = None
        self.calls: list[dict[str, Any]] = []
        self.pending: set[asyncio.Task[Any]] = set()
        self.stopping = False

    def remaining(self) -> float:
        remaining = 300.0 if self.deadline is None else self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('CoverUp case deadline expired')
        return remaining

    async def request(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append({'request': request, 'status': 'validating'})
        row = self.calls[-1]
        # Distinguish fresh native requests, including identical prompts in later passes.
        # The adapter forbids resuming an existing output directory. Transport retries
        # remain inside one model.generate operation and retain this same purpose.
        purpose = f'coverup_generation:{len(self.calls) - 1}'
        row['purpose'] = purpose
        task = asyncio.current_task()
        assert task is not None
        self.pending.add(task)
        try:
            if self.stopping:
                raise RuntimeError('Broker stopping')
            if request.get('model') != 'openai/gpt-6-luna' or request.get('temperature', 0) != 0:
                raise ValueError('Unexpected model or decoding configuration')
            messages, tools = responses_input(request)
            row['status'] = 'started'
            async with asyncio.timeout(self.remaining()):
                reply = await self.model.generate(messages, run_id=self.run_id, tools=tools or None,
                                                  purpose=purpose, sampling=False)
            result = chat_response(reply)
            row.update(status='completed', response=result)
            return result
        except BaseException as error:
            row.update(status='failed', error_type=type(error).__name__,
                       failure_stage='validation' if row['status'] == 'validating' else 'generation')
            raise
        finally:
            self.pending.discard(task)

    def start(self, loop: asyncio.AbstractEventLoop) -> str:
        broker = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: Any) -> None:
                return

            def do_POST(self) -> None:
                if self.path != '/v1/chat/completions' or not hmac.compare_digest(
                    self.headers.get('Authorization', ''), 'Bearer ' + broker.token
                ):
                    self.send_error(403)
                    return
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 2_000_000:
                    self.send_error(413)
                    return
                try:
                    request = json.loads(self.rfile.read(length))
                    remaining = broker.remaining()
                    future = asyncio.run_coroutine_threadsafe(broker.request(request), loop)
                    try:
                        result, status = future.result(timeout=remaining), 200
                    except TimeoutError:
                        future.cancel()
                        raise
                except BudgetExhausted:
                    result, status = {'error': 'campaign_budget_exhausted'}, 402
                except Exception as error:
                    result, status = {'error_type': type(error).__name__}, 400
                encoded = json.dumps(result).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(encoded)))
                self.end_headers()
                try:
                    self.wfile.write(encoded)
                except (BrokenPipeError, ConnectionResetError):
                    pass
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.server.block_on_close = False
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return f'http://127.0.0.1:{self.server.server_port}/v1/chat/completions'

    async def stop(self) -> None:
        self.stopping = True
        if self.server is not None:
            await asyncio.to_thread(self.close)
        tasks = list(self.pending)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=5)

    def close(self) -> None:
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if self.thread:
            self.thread.join(timeout=2)


async def run_coverup(config: CoverUpConfig, model: Model, output: Path) -> dict[str, Any]:
    """One independent run; passes accumulate tests as upstream does. No implicit paid model."""
    config.validate()
    if output.resolve().is_relative_to(Path(config.project_root).resolve()):
        raise ValueError('Output must be outside the project mounted into generated-test sandboxes')
    started = time.monotonic()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('CoverUp output must be new; existing native artifacts are preserved')
    output.mkdir(parents=True, exist_ok=True)
    output = output.resolve()
    tests, coverage_dir = output / 'tests', output / 'coverage'
    tests.mkdir()
    coverage_dir.mkdir()
    root = Path(config.project_root).resolve()
    receipt_path = Path(config.source_receipt) if config.source_receipt else (
        Path(__file__).resolve().parents[3] / 'artifacts/baselines/coverup-historical/source-receipt.json')
    receipt = json.loads(receipt_path.read_text())
    if receipt['commit'] != UPSTREAM_COMMIT:
        raise ValueError('Upstream receipt commit mismatch')
    probe = """import importlib.util,json,hashlib,pathlib,importlib.metadata
root=pathlib.Path(importlib.util.find_spec('coverup').origin).parent
print(json.dumps({'files':{'src/coverup/'+str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*.py')},'packages':{d.metadata['Name']:d.version for d in importlib.metadata.distributions()}}))"""
    installed = json.loads(subprocess.check_output([config.python, '-c', probe], text=True, timeout=30))
    expected = {k: v for k, v in receipt['files'].items() if k.startswith('src/coverup/') and k.endswith('.py')}
    if expected != installed['files']:
        raise ValueError('Installed upstream Python source differs from frozen archive')
    hashes = {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
    run_id = 'coverup-' + stable_hash({'config': asdict(config), 'source': hashes, 'upstream': UPSTREAM_COMMIT})[:24]
    ledger = getattr(model, 'ledger', None)
    if ledger is not None:
        ledger.configure_run(run_id, max_usd=config.max_usd, max_calls=config.max_calls,
                             max_tokens=config.max_tokens, wall_seconds=config.timeout)
    broker = Broker(model, run_id, deadline=started + config.timeout)
    url = broker.start(asyncio.get_running_loop())
    workers = []
    source_root = str(Path(__file__).resolve().parents[2])
    environment = {'PATH': f'{Path(config.python).parent}:/usr/bin:/bin', 'HOME': '/tmp',
                   'PYTHONPATH': source_root, 'PYTHONDONTWRITEBYTECODE': '1',
                   'LITELLM_LOCAL_MODEL_COST_MAP': 'True',
                   'OPENAI_API_KEY': 'local-coverup-dummy-not-provider-key'}
    try:
        for index in range(config.passes):
            remaining = config.timeout - (time.monotonic() - started)
            if remaining <= 0:
                break
            argv = ['--source-dir', str(Path(config.source_dir).resolve()), '--tests-dir', str(tests),
                    '--save-coverage-to', str(coverage_dir), '--model', 'openai/gpt-6-luna',
                    '--model-temperature', '0', '--max-attempts', '3', '--isolate-tests',
                    '--prompt-family', 'gpt-v2', '--repeat-tests', '5', '--no-install-missing-modules',
                    '--pytest-args', '--rootdir . -c /dev/null', '--max-concurrency', str(config.max_concurrency),
                    '--checkpoint', str(output / f'checkpoint-pass-{index + 1}.json'),
                    '--log-file', str(output / f'coverup-pass-{index + 1}.log'),
                    *[str(root / name) for name in config.module_files]]
            # Contains a local restricted token, never the real provider credential.
            worker = output / '.worker-config.json'
            atomic_json(worker, {'broker_url': url, 'broker_token': broker.token, 'project_root': str(root),
                                 'tests_dir': str(tests), 'argv': argv,
                                 'deadline_monotonic': broker.deadline})
            worker.chmod(0o600)
            process = await asyncio.create_subprocess_exec(
                config.python, '-m', 'adaptive_testgen.baselines.coverup_worker', str(worker),
                cwd=root, env=environment, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                start_new_session=True)
            timed_out = False
            try:
                stdout, _ = await asyncio.wait_for(process.communicate(), timeout=remaining)
            except (TimeoutError, asyncio.CancelledError) as error:
                import signal
                if process.returncode is None:
                    os.killpg(process.pid, signal.SIGKILL)
                stdout, _ = await asyncio.shield(process.communicate())
                timed_out = True
                if isinstance(error, asyncio.CancelledError):
                    (output / f'pass-{index + 1}.stdout').write_bytes(stdout)
                    atomic_json(output / 'interrupted.json', {'run_id': run_id, 'pass': index + 1, 'reason': 'cancelled'})
                    raise
            (output / f'pass-{index + 1}.stdout').write_bytes(stdout)
            workers.append({'pass': index + 1, 'returncode': process.returncode, 'timed_out': timed_out})
            if process.returncode != 0:
                break
    finally:
        await broker.stop()
        worker = output / '.worker-config.json'
        if worker.exists():
            worker.unlink()
        atomic_json(output / 'transport.json', {'run_id': run_id, 'calls': broker.calls})
    after = {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
    if hashes != after:
        raise RuntimeError('CoverUp modified prepared source')
    result = {'track': 'upstream_coverup_transport_sandbox_adaptation', 'upstream_commit': UPSTREAM_COMMIT,
              'run_id': run_id, 'config': asdict(config), 'source_hashes': hashes, 'passes': workers,
              'wall_seconds': time.monotonic() - started,
              'stop_reason': 'complete' if len(workers) == config.passes and all(w['returncode'] == 0 for w in workers) else 'timeout' if time.monotonic() - started >= config.timeout else 'worker_stopped',
              'upstream_receipt_sha256': sha256(receipt_path.read_bytes()).hexdigest(), 'environment': installed['packages'],
              'completed': len(workers) == config.passes and all(w['returncode'] == 0 for w in workers),
              'generated_tests': sorted(str(p.relative_to(output)) for p in tests.glob('*.py')),
              'worker_stop_cause': next(({'error_type': row['error_type'], 'failure_stage': row.get('failure_stage'),
                                        'request_index': index} for index, row in reversed(list(enumerate(broker.calls)))
                                       if row.get('status') == 'failed'), None),
              'native_metrics': 'preserved in coverage/checkpoints; shared final remeasurement is separate',
              'adaptations': ['Luna Responses transport and broker budget', 'native subprocess sandbox',
                              'preinstalled dependencies; runtime install disabled', 'Conda compatibility environment']}
    atomic_json(output / 'adaptation-result.json', result)
    return result


def main() -> None:
    import argparse

    from adaptive_testgen.generation.models import ReplayModel
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', required=True)
    parser.add_argument('--source-dir', required=True)
    parser.add_argument('--python', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-receipt')
    parser.add_argument('--module-file', action='append', default=[])
    parser.add_argument('--passes', type=int, default=3)
    parser.add_argument('--repeat', type=int, default=0)
    parser.add_argument('--wall-seconds', type=float, default=600)
    parser.add_argument('--max-usd', type=float, default=0.15)
    parser.add_argument('--max-calls', type=int, default=20)
    parser.add_argument('--max-tokens', type=int, default=200000)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--live', action='store_true')
    mode.add_argument('--replay', type=Path)
    parser.add_argument('--campaign', type=Path)
    args = parser.parse_args()
    if args.live and args.campaign is None:
        parser.error('--live requires the canonical absolute --campaign path')
    config = CoverUpConfig(args.project_root, args.source_dir, args.python,
                          module_files=tuple(args.module_file), source_receipt=args.source_receipt,
                          repeat=args.repeat, passes=args.passes, timeout=args.wall_seconds,
                          max_usd=args.max_usd, max_calls=args.max_calls, max_tokens=args.max_tokens)
    config.validate()
    model: Model
    if args.live:
        assert args.campaign is not None
        if not args.campaign.is_absolute():
            parser.error('--campaign must be absolute, including in frozen worktrees')
        model = live_broker_model(args.campaign, args.campaign.resolve().parent.parent / 'artifacts/api-calls')
    else:
        model = ReplayModel(json.loads(args.replay.read_text()))
    result = asyncio.run(run_coverup(config, model, args.output))
    print(json.dumps({k: result[k] for k in ('run_id', 'completed', 'stop_reason', 'wall_seconds', 'generated_tests')}, indent=2))
    if not result['completed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
