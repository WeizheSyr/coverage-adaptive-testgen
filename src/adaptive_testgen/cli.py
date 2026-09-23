"""Explicit offline/replay and live execution commands."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from adaptive_testgen.generation.engine import GenerationRun, RunConfig
from adaptive_testgen.generation.models import OpenAIResponsesModel, ReplayModel
from adaptive_testgen.runtime.campaign import load_campaign
from adaptive_testgen.runtime.scheduler import run_tasks
from adaptive_testgen.runtime.storage import atomic_json


def read_config(path: str) -> dict[str, Any]:
    return dict(json.loads(Path(path).read_text()))


def main() -> None:
    parser = argparse.ArgumentParser(prog="adaptive-testgen")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "batch"):
        command = sub.add_parser(name)
        command.add_argument("config")
        command.add_argument("--output", required=True)
        source = command.add_mutually_exclusive_group(required=True)
        source.add_argument("--replay", help="JSON list of saved responses; never calls API")
        source.add_argument(
            "--live", action="store_true", help="Paid requests under durable budget"
        )
        command.add_argument("--campaign", default="configs/campaign.json")
        command.add_argument("--ledger", help="Optional assertion: must equal campaign ledger")
        command.add_argument(
            "--max-usd", type=float, help="Optional assertion: must equal campaign ceiling"
        )
        command.add_argument("--concurrency", type=int, default=2)
    status = sub.add_parser("status")
    status.add_argument("path")
    args = parser.parse_args()
    if args.command == "status":
        root = Path(args.path)
        rows = []
        for path in sorted(root.rglob("checkpoint.json")):
            data = json.loads(path.read_text())["state"]
            rows.append(
                {
                    "path": str(path.parent),
                    "round": data["round"],
                    "accepted": sum(c["accepted"] for c in data["candidates"]),
                    "completed": bool(data.get("result")),
                }
            )
        print(json.dumps(rows, indent=2))
        return
    payload = read_config(args.config)
    if args.live and (payload.get("dry_run_only") or payload.get("requires_separate_authorization")):
        parser.error("This is a planning-only matrix; freeze an authorized protocol before live execution")
    configs = payload["runs"] if args.command == "batch" else [payload]
    if args.live and args.max_usd is not None and (args.max_usd <= 0 or args.max_usd > 200):
        parser.error("This implementation's authorized cumulative ceiling is $200")
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    replies = json.loads(Path(args.replay).read_text()) if args.replay else None

    async def execute() -> list[dict[str, Any]]:
        execution_limit = asyncio.Semaphore(args.concurrency)
        ledger = load_campaign(Path(args.campaign)) if args.live else None
        if ledger:
            if args.ledger and Path(args.ledger).resolve() != ledger.path:
                raise ValueError("All tracks must use the campaign's canonical ledger")
            if args.max_usd is not None and args.max_usd != ledger.limits["usd"]:
                raise ValueError(
                    "Use per-run max_usd for smaller budgets; campaign ceiling is fixed"
                )
        model = (
            OpenAIResponsesModel(
                ledger, ledger.path.parent / "api-calls", concurrency=args.concurrency
            )
            if ledger
            else None
        )
        tasks: list[tuple[str, Callable[[], Awaitable[dict[str, Any]]]]] = []
        for values in configs:
            config = RunConfig(**values)
            if args.live:
                if config.model_identity != "gpt-6-luna:none" or config.backend != "bubblewrap":
                    raise ValueError("Live config must name gpt-6-luna:none and bubblewrap")
            adapter = model if model is not None else ReplayModel(replies or [])
            temporary = GenerationRun(config, adapter, output, execution_semaphore=execution_limit)
            run_output = output / temporary.run_id if args.command == "batch" else output
            run = GenerationRun(config, adapter, run_output, execution_semaphore=execution_limit)
            tasks.append((run.run_id, run.run))
        return await run_tasks(tasks, args.concurrency)

    outcomes = asyncio.run(execute())
    atomic_json(output / "batch-status.json", outcomes)
    print(
        json.dumps([{k: v for k, v in row.items() if k != "result"} for row in outcomes], indent=2)
    )
    if any(row["status"] != "completed" for row in outcomes):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
