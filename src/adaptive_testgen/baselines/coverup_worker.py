"""Keyless historical CoverUp bootstrap; only transport and test dispatch are adapted."""
from __future__ import annotations

import asyncio
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class BrokerStopped(RuntimeError):
    pass


def transport_timeout(config: dict[str, Any]) -> float:
    """Same-host monotonic case budget includes local broker queueing."""
    deadline = config.get('deadline_monotonic')
    if deadline is None:
        return 300.0
    if type(deadline) not in {int, float} or not math.isfinite(deadline):
        raise ValueError('Invalid native transport deadline')
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise BrokerStopped('CoverUp case deadline expired')
    return float(remaining)


def main() -> None:
    config = json.loads(Path(sys.argv[1]).read_text())
    os.environ['OPENAI_API_KEY'] = 'local-coverup-dummy-not-provider-key'
    import coverup.coverup as upstream
    import coverup.llm as llm
    import litellm

    from adaptive_testgen.baselines.coverup_sandbox import install_native_sandbox

    # Luna metadata is explicit; prompts are never labeled as a historical GPT-4o run.
    litellm.register_model({'openai/gpt-6-luna': {
        'max_tokens': 272000, 'max_input_tokens': 272000, 'max_output_tokens': 2048,
        'input_cost_per_token': 0.10 / 1e6, 'output_cost_per_token': 0.50 / 1e6,
        'litellm_provider': 'openai', 'mode': 'chat', 'supports_function_calling': True}})

    def send(request: dict[str, Any]) -> Any:
        data = json.dumps(request).encode()
        http = urllib.request.Request(config['broker_url'], data=data, method='POST', headers={
            'Content-Type': 'application/json', 'Authorization': 'Bearer ' + config['broker_token']})
        try:
            with urllib.request.urlopen(http, timeout=transport_timeout(config)) as response:
                return litellm.ModelResponse(**json.load(response))
        except urllib.error.HTTPError as error:
            # No upstream retry loop here: the trusted broker owns bounded retries/accounting.
            raise BrokerStopped(f'Broker stopped HTTP {error.code}') from None

    async def adapted_send(self: Any, request: dict[str, Any], ctx: object) -> Any:
        return await asyncio.to_thread(send, request)

    llm.Chatter._send_request = adapted_send
    install_native_sandbox(Path(config['project_root']), Path(config['tests_dir']), sys.executable)
    sys.argv = ['coverup', *config['argv']]
    try:
        status = upstream.main()
    except BrokerStopped as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(75) from None
    raise SystemExit(status or 0)


if __name__ == '__main__':
    main()
