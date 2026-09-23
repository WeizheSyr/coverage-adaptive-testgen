"""Compact, lossless presentation of original coverage coordinates."""
from __future__ import annotations

import json

from adaptive_testgen.schema import Target


def target_anchors(source: str, targets: set[Target], path: str) -> dict[str, str]:
    """Quote original physical target lines; never infer rendered AST positions."""
    if any(target.path != path for target in targets):
        raise ValueError("Target anchors require one original file")
    lines = source.splitlines()
    numbers = {target.line for target in targets}
    numbers.update(target.end for target in targets if target.end is not None and target.end > 0)
    if any(number < 1 or number > len(lines) for number in numbers):
        raise ValueError("Target anchor outside original source")
    return {str(number): lines[number - 1] for number in sorted(numbers)}


def render_targets(targets: set[Target], path: str, *, anchors: dict[str, str] | None = None) -> str:
    if any(target.path != path for target in targets):
        raise ValueError("Compact target coordinates require one original file")
    payload: dict[str, object] = {
        "path": path,
        "lines": sorted(target.line for target in targets if target.end is None),
        "branches": sorted([target.line, target.end] for target in targets if target.end is not None),
    }
    if anchors is not None:
        payload["original_source_at_targets"] = anchors
    return json.dumps(payload, separators=(",", ":"))
