"""Versioned JSON boundaries shared by execution and generation layers."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from typing import Any, Literal

SCHEMA_VERSION = 1


def stable_hash(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class Target:
    """Original project-relative file and line or SlipCover branch coordinates."""

    path: str
    line: int
    end: int | None = None

    @property
    def kind(self) -> str:
        return "line" if self.end is None else "branch"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Coverage:
    universe: set[Target] = field(default_factory=set)
    covered: set[Target] = field(default_factory=set)

    @property
    def missing(self) -> set[Target]:
        return self.universe - self.covered

    def to_dict(self) -> dict[str, Any]:
        def key(t: Target) -> tuple[str, int, int]:
            return (t.path, t.line, -1 if t.end is None else t.end)

        return {
            "universe": [t.to_dict() for t in sorted(self.universe, key=key)],
            "covered": [t.to_dict() for t in sorted(self.covered, key=key)],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Coverage:
        return cls(**{k: {Target(**t) for t in data[k]} for k in ("universe", "covered")})

    def rates(self) -> dict[str, float | None]:
        result: dict[str, float | None] = {}
        for kind in ("line", "branch"):
            targets = {t for t in self.universe if t.kind == kind}
            result[kind] = len(targets & self.covered) / len(targets) if targets else None
        return result


Outcome = Literal[
    "passed",
    "syntax",
    "import",
    "collection",
    "runtime",
    "assertion",
    "timeout",
    "no_tests",
    "skipped",
    "infrastructure",
    "unstable",
]


@dataclass
class ExecutionResult:
    outcome: Outcome
    coverage: Coverage = field(default_factory=Coverage)
    collected: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    duration: float = 0.0
    stdout: str = ""
    stderr: str = ""
    returncode: int | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["coverage"] = self.coverage.to_dict()
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExecutionResult:
        return cls(**{**data, "coverage": Coverage.from_dict(data["coverage"])})


@dataclass
class ContextView:
    text: str
    strategy: str
    retained_lines: list[int]
    source_hash: str
    fallback_reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0

    def __post_init__(self) -> None:
        values = asdict(self)
        if any(type(value) is not int or value < 0 for value in values.values()):
            raise ValueError("Usage counts must be nonnegative integers")
        if self.cached_tokens + self.cache_write_tokens > self.input_tokens:
            raise ValueError("Cached/write tokens exceed input tokens")
        if self.reasoning_tokens > self.output_tokens:
            raise ValueError("Reasoning tokens exceed output tokens")


@dataclass
class ModelReply:
    text: str
    usage: Usage = field(default_factory=Usage)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
