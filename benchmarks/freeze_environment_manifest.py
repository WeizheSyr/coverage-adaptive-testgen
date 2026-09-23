"""Join source, environment locks, and independently repeated probe evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def hashed(path: Path) -> dict[str, str]:
    return {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--environment-index", type=Path, required=True)
    parser.add_argument("--reconstruction", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; choose a new immutable manifest")
    source_path = args.source_manifest.resolve()
    manifest = json.loads(source_path.read_text())
    index = json.loads(args.environment_index.read_text())
    def coverage_universe(directory: Path, target: dict) -> tuple[list[int], list[list[int]]]:
        path = directory / "modules" / target["module"] / "coverage.json"
        if not path.exists():
            return [], []
        files = json.loads(path.read_text()).get("files", {})
        key = "/sut/" + target["file"]
        data = files.get(key)
        if data is None:
            data = next((value for name, value in files.items() if name.endswith(key.removeprefix("/sut"))), {})
        lines = sorted(set(data.get("executed_lines", []) + data.get("missing_lines", [])))
        branches = sorted({tuple(branch) for branch in data.get("executed_branches", []) + data.get("missing_branches", [])})
        return lines, [list(branch) for branch in branches]

    environments = {}
    for project in sorted(manifest["projects"]):
        directory = ROOT / index[project]
        record_path = directory / "project-result.json"
        record = json.loads(record_path.read_text())
        rebuild_path = args.reconstruction.resolve() / project / "rebuild-result.json"
        rebuild = json.loads(rebuild_path.read_text()) if rebuild_path.exists() else {}
        locks = {name: hashed(directory / name) for name in [
            "conda-linux-64-explicit.txt", "pip-requirements.txt", "pip-freeze.txt", "runtime-requirements.txt"]}
        environments[project] = {"environment": record["environment"], "locks": locks,
                                 "original_probe": hashed(record_path),
                                 "reconstruction": hashed(rebuild_path) if rebuild_path.exists() else None,
                                 "reconstruction_passed": bool(rebuild.get("ready")),
                                 "distribution_versions_equal": bool(rebuild.get("distribution_versions_equal"))}
        probes = {row["target_id"]: row for row in record["modules"]}
        rebuilt_probes = {row["target_id"]: row for row in rebuild.get("modules", [])}
        for target in manifest["targets"]:
            if target["project"] != project:
                continue
            probe = probes.get(target["target_id"], {})
            repeated = rebuilt_probes.get(target["target_id"], {})
            current_source = ROOT / "artifacts/benchmarks/sources" / project / target["file"]
            current_hash = hashlib.sha256(current_source.read_bytes()).hexdigest()
            same_source = probe.get("source_sha256") == target["source_sha256"] == repeated.get("source_sha256") == current_hash
            same_denominator = probe.get("coverage_denominator") == repeated.get("coverage_denominator")
            original_universe = coverage_universe(directory, target)
            rebuilt_universe = coverage_universe(args.reconstruction.resolve() / project, target)
            same_targets = original_universe == rebuilt_universe
            declared = probe.get("coverage_denominator") or {}
            universe_valid = (len(original_universe[0]) == declared.get("lines")
                              and len(original_universe[1]) == declared.get("branches"))
            passed = bool(same_source and same_denominator and same_targets and universe_valid and probe.get("status") == "import_coverage_probe_passed"
                          and repeated.get("status") == "import_coverage_probe_passed" and rebuild.get("ready"))
            target["runtime_validation"] = {"environment": record["environment"], "passed": passed,
                                             "original_import_passed": probe.get("import_passed", False),
                                             "reconstructed_import_passed": repeated.get("import_passed", False),
                                             "stable_denominator": same_denominator,
                                             "stable_target_universe": same_targets and universe_valid,
                                             "target_universe_sha256": hashlib.sha256(json.dumps(original_universe).encode()).hexdigest(),
                                             "coverage_denominator": probe.get("coverage_denominator"),
                                             "source_hash_matches": same_source}
            target["status"] = "environment_import_coverage_verified" if passed else "environment_validation_incomplete"
    manifest["source_manifest"] = hashed(source_path)
    manifest["environments"] = environments
    passed_count = sum(target["runtime_validation"]["passed"] for target in manifest["targets"])
    manifest["environment_validation"] = {"passed_modules": passed_count, "total_modules": len(manifest["targets"]),
                                          "all_passed": passed_count == len(manifest["targets"]),
                                          "scope": "Source identities, locked environment reconstruction, independent module imports and stable SlipCover denominators. Not generated-test quality or experimental results."}
    manifest["ready_for_experiment"] = False
    manifest["remaining_gate"] = "Formal experiment protocol, frozen code/config/model/prices and run budget remain separate from environment verification"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
