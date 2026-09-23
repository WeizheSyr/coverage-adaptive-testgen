"""Compact, lossless presentation of original coverage coordinates."""
from __future__ import annotations

import json

from adaptive_testgen.schema import Target


def render_targets(targets: set[Target], path: str) -> str:
    if any(target.path != path for target in targets):
        raise ValueError("Compact target coordinates require one original file")
    return json.dumps({
        "path": path,
        "lines": sorted(target.line for target in targets if target.end is None),
        "branches": sorted([target.line, target.end] for target in targets if target.end is not None),
    }, separators=(",", ":"))
