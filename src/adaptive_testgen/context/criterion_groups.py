"""Deterministic bounded criterion scheduling; never changes global coverage."""
from __future__ import annotations

import json
from typing import Any

from adaptive_testgen.schema import Target


def criterion_key(target: Target) -> str:
    return json.dumps(target.to_dict(), sort_keys=True, separators=(',', ':'))


def choose_criterion(missing: set[Target], attempts: dict[str, int], *,
                     exclude: Target | None = None) -> Target | None:
    branches = {target for target in missing if target.end is not None}
    choices = branches or missing
    if exclude is not None:
        choices = choices - {exclude}
    return min(choices, key=lambda t: (attempts.get(criterion_key(t), 0),
                                      t.path, t.line, t.end if t.end is not None else 0),
               default=None)


def initial_group_state() -> dict[str, Any]:
    return {'attempts': {}, 'current': None, 'consecutive_failures': 0, 'enabled': False}


def completed_attempt(state: dict[str, Any], *, accepted: bool, executed: bool) -> None:
    """Only executed candidate completions count; formatting/tool turns do not."""
    if not executed or state['current'] is None:
        return
    target = Target(**state['current'])
    key = criterion_key(target)
    state['attempts'][key] = state['attempts'].get(key, 0) + 1
    state['consecutive_failures'] = 0 if accepted else state['consecutive_failures'] + 1
