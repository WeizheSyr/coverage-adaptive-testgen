"""Single-writer, crash-safe checkpoints and append-only event journals."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
from pathlib import Path
from typing import Any

from adaptive_testgen.schema import SCHEMA_VERSION, stable_hash


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    descriptor = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class RunStore:
    def __init__(self, path: Path):
        self.path = path
        path.mkdir(parents=True, exist_ok=True)
        self._lock = (path / ".lock").open("a+")
        try:
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self._lock.close()
            raise RuntimeError(f"Run already has a writer: {path}") from None

    def close(self) -> None:
        if not self._lock.closed:
            fcntl.flock(self._lock, fcntl.LOCK_UN)
            self._lock.close()

    def __enter__(self) -> RunStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def event(self, kind: str, **data: Any) -> None:
        with (self.path / "events.jsonl").open("a") as stream:
            stream.write(json.dumps({"event": kind, **data}, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def save(self, state: dict[str, Any]) -> None:
        checkpoint = self.path / "checkpoint.json"
        envelope = {"schema_version": SCHEMA_VERSION, "state": state, "sha256": stable_hash(state)}
        if checkpoint.exists():
            # Only rotate a checkpoint that still passes validation.
            self.load()
            shutil.copy2(checkpoint, self.path / "checkpoint.previous.json")
        atomic_json(checkpoint, envelope)

    def load(self, *, previous: bool = False) -> dict[str, Any] | None:
        file = self.path / ("checkpoint.previous.json" if previous else "checkpoint.json")
        if not file.exists():
            return None
        payload = json.loads(file.read_text())
        if payload.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported checkpoint schema")
        state: dict[str, Any] = payload["state"]
        if payload.get("sha256") != stable_hash(state):
            raise ValueError("Checkpoint checksum mismatch; inspect previous checkpoint explicitly")
        return state
