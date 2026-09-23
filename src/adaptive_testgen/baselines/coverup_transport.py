"""Lossless supported-subset Chat/Responses conversion for historical CoverUp."""
from __future__ import annotations

from typing import Any

from adaptive_testgen.schema import ModelReply


def responses_input(request: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    messages = []
    for message in request['messages']:
        role = message['role']
        if role == 'tool':
            messages.append({'type': 'function_call_output', 'call_id': message['tool_call_id'],
                             'output': message['content']})
            continue
        if role not in {'system', 'user', 'assistant'}:
            raise ValueError(f'Unsupported CoverUp chat role: {role}')
        if message.get('content'):
            messages.append({'role': role, 'content': message['content']})
        for call in (message.get('tool_calls') or []):
            if call.get('type') != 'function':
                raise ValueError('Unsupported chat tool call type')
            messages.append({'type': 'function_call', 'call_id': call['id'],
                             'name': call['function']['name'], 'arguments': call['function']['arguments']})
    tools = []
    for tool in request.get('tools', []):
        if tool['type'] != 'function':
            raise ValueError('Unsupported CoverUp tool schema')
        function = tool['function']
        tools.append({'type': 'function', **function, 'strict': False})
    return messages, tools


def chat_response(reply: ModelReply, model: str = 'openai/gpt-6-luna') -> dict[str, Any]:
    calls = [{'id': call['call_id'], 'type': 'function',
              'function': {'name': call['name'], 'arguments': call['arguments']}}
             for call in reply.tool_calls]
    message: dict[str, Any] = {'role': 'assistant', 'content': reply.text}
    if calls:
        message['tool_calls'] = calls
    return {'id': reply.raw.get('id', 'offline-coverup'), 'object': 'chat.completion',
            'created': 0, 'model': model,
            'choices': [{'index': 0, 'finish_reason': 'tool_calls' if calls else 'stop', 'message': message}],
            'usage': {'prompt_tokens': reply.usage.input_tokens, 'completion_tokens': reply.usage.output_tokens,
                      'total_tokens': reply.usage.input_tokens + reply.usage.output_tokens}}
