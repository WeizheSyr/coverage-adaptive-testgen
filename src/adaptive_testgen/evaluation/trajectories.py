"""Observed run prefixes, distinct from independently restarted budget cells."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from adaptive_testgen.schema import Coverage


def trajectory(result: dict[str, Any]) -> list[dict[str, Any]]:
    initial = Coverage.from_dict(result["initial_coverage"])
    previous = initial.covered
    points = []
    elapsed = cost = 0.0
    snapshots = [(0, initial, 0.0, {"actual_usd": 0.0, "reserved_usd": 0.0})]
    for candidate in result["candidates"]:
        if "coverage_after" not in candidate:
            raise ValueError("This run predates coverage prefix snapshots")
        current = Coverage.from_dict(candidate["coverage_after"])
        if current.universe != initial.universe or not previous <= current.covered:
            raise ValueError("Nonmonotone accepted coverage or changed denominator")
        if not candidate["accepted"] and current.covered != previous:
            raise ValueError("Rejected candidate changed accepted coverage")
        previous = current.covered
        snapshots.append(
            (
                candidate["round"] + 1,
                current,
                candidate["elapsed"],
                candidate.get("budget_after", {}),
            )
        )
    for round_id, coverage, seconds, budget in snapshots:
        actual = budget.get("actual_usd")
        if seconds < elapsed or (actual is not None and actual < cost):
            raise ValueError("Nonmonotone prefix cost/time")
        elapsed = seconds
        cost = actual if actual is not None else cost
        row = {
            "run_id": result["run_id"],
            "round": round_id,
            "wall_seconds": seconds,
            "actual_usd": actual,
            "reserved_usd": budget.get("reserved_usd"),
            "final_valid": result["valid"],
        }
        for kind in ("line", "branch"):
            targets = {t for t in coverage.universe if t.kind == kind}
            row[kind + "_rate"] = (
                len(coverage.covered & targets) / len(targets) if targets else None
            )
        points.append(row)
    return points


def write_trajectories(paths: list[Path], output: Path, *, plots: bool = True) -> None:
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "prefixes.csv"
    if destination.exists():
        raise FileExistsError(destination)
    rows = [row for path in paths for row in trajectory(json.loads(path.read_text()))]
    if not rows:
        raise ValueError("No trajectories")
    with destination.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    if not plots:
        return
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    for run_id in sorted({r["run_id"] for r in rows}):
        selected = [
            r
            for r in rows
            if r["run_id"] == run_id
            and r["final_valid"]
            and r["actual_usd"] is not None
            and r["reserved_usd"] == 0
        ]
        for axis, kind in zip(axes, ("line", "branch"), strict=True):
            known = [r for r in selected if r[kind + "_rate"] is not None]
            axis.step(
                [r["actual_usd"] for r in known],
                [r[kind + "_rate"] for r in known],
                where="post",
                alpha=0.4,
                linewidth=1,
            )
            axis.set(
                xlabel="Settled API cost (USD)",
                ylabel=f"{kind.title()} coverage",
                ylim=(-0.02, 1.02),
            )
            axis.grid(alpha=0.2)
    fig.suptitle("Accepted-suite prefixes; each line is one independent run")
    fig.savefig(output / "coverage_cost_prefixes.png", dpi=200)
    fig.savefig(output / "coverage_cost_prefixes.pdf")
    plt.close(fig)
