#!/usr/bin/env python
"""Recompute the preregistered engineering pilot, preserving every independent cell."""

from __future__ import annotations

import argparse
import itertools
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev

from adaptive_testgen.evaluation import build_report, write_report
from adaptive_testgen.evaluation.trajectories import write_trajectories
from adaptive_testgen.generation.engine import RunConfig
from adaptive_testgen.schema import stable_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", default="configs/pilot-v1.json")
    parser.add_argument("--results", default="artifacts/pilot-v1")
    parser.add_argument("--ledger", default="artifacts/api-budget.json")
    parser.add_argument("--output", required=True)
    parser.add_argument("--batch-status", default="artifacts/pilot-v1/batch-status.json")
    args = parser.parse_args()
    protocol = json.loads(Path(args.protocol).read_text())
    expected = {stable_hash(asdict(RunConfig(**r)))[:24] for r in protocol["runs"]}
    paths = sorted(Path(args.results).glob("*/result.json"))
    raw = [json.loads(p.read_text()) for p in paths]
    if {r["run_id"] for r in raw} != expected or len(raw) != len(expected):
        raise ValueError("Incomplete or unexpected pilot cells")
    report = build_report(
        paths,
        ledger_paths=(args.ledger,),
        expected_run_ids=sorted(expected),
        batch_status_paths=(args.batch_status,),
    )
    if any(r["fingerprints"]["generator"]["dirty"] for r in raw):
        raise ValueError("Pilot generator was not frozen")
    output = Path(args.output)
    write_report(report, output, plots=True)
    write_trajectories(paths, output / "figures")

    def label(row):
        return "/".join(row["variant"][k] for k in ("strategy", "history"))

    groups = defaultdict(list)
    for row in report["runs"]:
        groups[label(row)].append(row)
    summary = []
    for name, rows in sorted(groups.items()):
        entry = {"variant": name, "runs": len(rows)}
        for kind in ("line", "branch"):
            values = [r[kind]["rate"] for r in rows if r[kind]["rate"] is not None]
            entry[kind] = {
                "mean": mean(values) if values else None,
                "std": stdev(values) if len(values) > 1 else None,
                "n": len(values),
            }
        entry.update(
            actual_usd=sum(r["cost"]["actual_usd"] for r in rows),
            calls=sum(r["cost"]["calls"] for r in rows),
            wall_seconds_mean=mean(r["wall_seconds"] for r in rows),
        )
        summary.append(entry)
    # Exact project-level paired sign permutation, 3 clusters; exploratory only.
    tests = []
    for left, right in itertools.combinations(sorted(groups), 2):

        def key(r):
            return (r["project"], r["target_file"], r["qualname"], r["repeat"])

        a, b = {key(r): r for r in groups[left]}, {key(r): r for r in groups[right]}
        for metric in ("line", "branch"):
            clusters = defaultdict(list)
            for k in a.keys() & b.keys():
                x, y = a[k][metric]["rate"], b[k][metric]["rate"]
                if x is not None and y is not None:
                    clusters[k[0]].append(y - x)
            values = [mean(v) for v in clusters.values()]
            effect = mean(values)
            null = [
                mean(s * v for s, v in zip(signs, values, strict=True))
                for signs in itertools.product((-1, 1), repeat=len(values))
            ]
            p = sum(abs(v) >= abs(effect) - 1e-12 for v in null) / len(null)
            tests.append(
                {
                    "left": left,
                    "right": right,
                    "metric": metric,
                    "project_n": len(values),
                    "difference_right_minus_left": effect,
                    "p_exact": p,
                }
            )
    running = 0
    for rank, test in enumerate(sorted(tests, key=lambda t: t["p_exact"])):
        running = max(running, min(1, test["p_exact"] * (len(tests) - rank)))
        test["p_holm"] = running
    outcomes = Counter(c["outcome"] for r in raw for c in r["candidates"])
    fallbacks = Counter(
        c["view"]["fallback_reason"]
        for r in raw
        for c in r["contexts"]
        if c["view"]["fallback_reason"]
    )
    strata = defaultdict(list)
    selections = {
        (r["project"], r["file"], r["qualname"]): r["stratum"] for r in protocol["selection"]
    }
    for row in report["runs"]:
        stratum = selections[(Path(row["project"]).name, row["target_file"], row["qualname"])]
        strata[(label(row), stratum)].append(row)
    strata_rows = [
        {
            "variant": v,
            "stratum": s,
            "n": len(rows),
            "line_mean": mean(r["line"]["rate"] for r in rows if r["line"]["rate"] is not None),
            "branch_mean": mean(
                r["branch"]["rate"] for r in rows if r["branch"]["rate"] is not None
            ),
        }
        for (v, s), rows in sorted(strata.items())
    ]
    evidence = {
        "summary": summary,
        "exact_tests": tests,
        "strata": strata_rows,
        "candidate_outcomes": dict(outcomes),
        "context_fallbacks": dict(fallbacks),
        "protocol_sha256": sha256(Path(args.protocol).read_bytes()).hexdigest(),
        "source_results": [
            {"path": str(p), "sha256": sha256(p.read_bytes()).hexdigest()} for p in paths
        ],
    }
    (output / "pilot-statistics.json").write_text(json.dumps(evidence, indent=2) + "\n")
    table = [
        "| Variant | Runs | Line mean ± SD | Branch mean ± SD | Known API USD | Calls |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s in summary:
        table.append(
            f"| {s['variant']} | {s['runs']} | {s['line']['mean']:.4f} ± {s['line']['std']:.4f} | {s['branch']['mean']:.4f} ± {s['branch']['std']:.4f} | {s['actual_usd']:.6f} | {s['calls']} |"
        )
    (output / "analysis-report.md").write_text(
        "# Engineering pilot analysis\n\nQuestion: can the frozen platform execute and audit full/CFG × retain/reset generation at a common per-run budget? Primary outcomes: final valid original-source line and branch coverage; cost is end-to-end request usage.\n\n"
        + "\n".join(table)
        + "\n\n72 independent runs, 6 methods, 3 deliberately selected projects, 3 repeats per cell. Provider rejections are terminal observations; their accepted suites are independently remeasured from preserved checkpoints. Known USD is a lower bound when requests lack usage; unresolved reservations remain in report.json. c5a4dba wall timings exclude initialization; API accounting includes all requests. Run SD includes task heterogeneity; project-cluster contrasts and exact tests are in stats-appendix.md/report.json. No best-of selection.\n\nClaim candidate: the platform supports audited comparative runs on these selected methods. Evidence: complete cells, stable-suite replay, ledger reconciliation and frozen source hashes. Allowed wording: engineering pilot completed. Forbidden: universally better coverage or proven minimal slicing. Uncertainty: small selected project set and saturated targets. Decision: keep readiness claim; test efficacy on the frozen full protocol.\n"
    )
    (output / "stats-appendix.md").write_text(
        "# Statistical appendix\n\nAll repeats retained. Nonparametric paired project-level sign permutation avoids a normality assumption with only three clusters; it assumes exchangeable/symmetric null signs. Report absolute percentage-point effects and project-cluster bootstrap95% CIs (report.json; seed0;2000 resamples). Holm correction over12 exploratory line/branch pairwise contrasts. No confirmatory winner claim: pilot projects were purposefully selected and three clusters give coarse inference. Zero-branch cells are NA, not100%; denominator counts remain in report.json. Run-level descriptive SD is not a confidence interval.\n\n```json\n"
        + json.dumps(tests, indent=2)
        + "\n```\n"
    )
    (output / "figure-catalog.md").write_text(
        "# Figure catalog\n\n- coverage_endpoints.png/pdf: each point is one independent run; final coverage versus settled API USD or wall time; no error bars. Purpose: identify saturation, spread and cost range, not rank methods causally. Interpret alongside exact numeric table and paired intervals.\n- figures/coverage_cost_prefixes.png/pdf: each line is an accepted-suite prefix of one run; failed candidates consume budget without increasing coverage. Purpose: reveal stagnation and the cost of reaching coverage; prefixes are not independent budget experiments. Curves with invalid final replay or unresolved spend are omitted explicitly by the plotting rule; CSV preserves flags.\n\nDecision: use these diagnostics to choose formal budgets/repeats, not to select the best repeat.\n"
    )
    print(
        json.dumps(
            {
                "runs": len(raw),
                "usd": sum(s["actual_usd"] for s in summary),
                "outcomes": dict(outcomes),
                "fallbacks": dict(fallbacks),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
