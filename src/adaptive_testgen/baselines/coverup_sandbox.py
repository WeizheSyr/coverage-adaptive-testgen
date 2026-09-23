"""Execute unchanged historical SlipCover/pytest commands inside a fresh sandbox.

This layer preserves upstream return codes, coverage JSON and acceptance decisions.
It is not the shared-harness Runner and never admits/rejects tests independently.
"""
from __future__ import annotations

import asyncio
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def sandbox_command(arguments: list[Any], *, project_root: Path, tests_dir: Path,
                    python: str, timeout: float = 60, check: bool = False) -> subprocess.CompletedProcess[bytes]:
    args = [str(arg) for arg in arguments]
    if args[:3] != [python, '-m', 'slipcover'] or '--out' not in args:
        raise ValueError('Only native SlipCover test commands are authorized')
    if '-m' not in args[3:] or args[args.index('-m', 3) + 1] != 'pytest':
        raise ValueError('Expected upstream pytest command')
    bwrap = shutil.which('bwrap')
    if not bwrap:
        raise RuntimeError('Bubblewrap unavailable; CoverUp execution fails closed')
    project_root, tests_dir = project_root.resolve(), tests_dir.resolve()
    coverage_output = Path(args[args.index('--out') + 1]).resolve()
    # Native paths must remain identical so CoverUp's filename-indexed CFG matches.
    with tempfile.TemporaryDirectory(prefix='coverup-native-sandbox-') as temporary:
        scratch = Path(temporary)
        output = scratch / 'coverage.json'
        output.touch()
        prefix = [bwrap, '--unshare-all', '--die-with-parent', '--new-session', '--cap-drop', 'ALL']
        for mount in ('/usr', '/lib', '/lib64', str(Path(python).resolve().parent.parent)):
            if Path(mount).exists():
                prefix.extend(['--ro-bind', mount, mount])
        prefix.extend(['--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
                       '--ro-bind', str(project_root), str(project_root),
                       '--ro-bind', str(tests_dir), str(tests_dir),
                       '--bind', str(output), str(coverage_output),
                       '--chdir', str(project_root)])
        environment = {'PATH': f'{Path(python).parent}:/usr/bin:/bin', 'HOME': '/tmp', 'TMPDIR': '/tmp',
                       'LANG': 'C.UTF-8', 'PYTHONPATH': str(project_root),
                       'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONHASHSEED': '0'}
        command = [python, str(Path(__file__).with_name('coverup_limits.py')), *prefix, *args]
        log = (scratch / 'stdout').open('w+b')
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   env=environment, start_new_session=True)
        try:
            process.communicate(timeout=timeout)
            log.seek(0)
            stdout = log.read()
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            log.seek(0)
            stdout = log.read()
            log.close()
            raise subprocess.TimeoutExpired(args, timeout, output=stdout) from None
        log.close()
        result = subprocess.CompletedProcess(args, process.returncode, stdout)
        if output.stat().st_size:
            coverage_output.write_bytes(output.read_bytes())
        if check:
            result.check_returncode()
        return result


def install_native_sandbox(project_root: Path, tests_dir: Path, python: str) -> None:
    """Patch only testrunner's two process-dispatch globals; source files stay unchanged."""
    from types import SimpleNamespace

    import coverup.testrunner as runner

    def run(args: list[Any], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return sandbox_command(args, project_root=project_root, tests_dir=tests_dir, python=python,
                               timeout=kwargs.get('timeout', 60), check=kwargs.get('check', False))

    async def run_async(args: list[Any], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return await asyncio.to_thread(run, args, **kwargs)
    runner.subprocess_run = run_async
    runner.subprocess = SimpleNamespace(run=run, CalledProcessError=subprocess.CalledProcessError,
                                       PIPE=subprocess.PIPE, STDOUT=subprocess.STDOUT)
