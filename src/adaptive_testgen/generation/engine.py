"""Nested generation/repair loop with original-source execution and durable state."""

from __future__ import annotations

import ast
import asyncio
import json
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from adaptive_testgen.analysis.source import select_target
from adaptive_testgen.context import LLMLingua2Compressor, LLMLingua2Config, build_context
from adaptive_testgen.context.compression import SubprocessLLMLingua2Compressor
from adaptive_testgen.context.criterion_groups import (
    choose_criterion,
    completed_attempt,
    initial_group_state,
)
from adaptive_testgen.context.dependencies import StaticDependencyProvider
from adaptive_testgen.context.targets import render_targets, target_anchors
from adaptive_testgen.execution import Runner
from adaptive_testgen.generation.models import (
    Model,
    ProviderFailure,
    ReplayModel,
    response_termination,
)
from adaptive_testgen.generation.salvage import salvage_candidate
from adaptive_testgen.runtime.budget import BudgetExhausted
from adaptive_testgen.runtime.storage import RunStore, atomic_json
from adaptive_testgen.schema import ContextView, Coverage, ExecutionResult, Target, stable_hash


@dataclass
class RunConfig:
    project_root: str
    target_file: str
    qualname: str | None = None
    module_name: str | None = None
    strategy: str = "cfg"
    history: str = "reset"
    dependencies: str = "prefetch"
    support_policy: str = "native"
    source_presentation: str = "reconstruct"
    criterion_policy: str = "all_remaining"
    max_rounds: int = 20
    max_stagnation: int = 5
    format_repair_policy: str = "generic"
    max_format_repairs: int = 2
    max_tool_rounds: int = 4
    stability_repeats: int = 2
    timeout: float = 30.0
    python: str = sys.executable
    backend: str = "bubblewrap"
    repeat: int = 0
    budget_label: str = "default"
    model_identity: str = "replay"
    initial_tests: dict[str, str] | None = None
    compression: dict[str, Any] | None = None
    compression_runtime: dict[str, Any] | None = None
    history_seed: list[dict[str, str]] | None = None
    intervention: str | None = None
    max_usd: float = 0.25
    max_tokens: int = 100000
    max_calls: int = 40
    wall_seconds: float = 600.0

    def validate(self) -> None:
        if self.strategy not in {
            "full", "cfg", "dependency", "llmlingua2", "legacy_backward", "adaptive"
        }:
            raise ValueError("Unknown context strategy")
        if self.strategy == "llmlingua2" and not self.compression:
            raise ValueError("Compression configuration required")
        if min(self.max_usd, self.max_tokens, self.max_calls, self.wall_seconds) <= 0:
            raise ValueError("Run budgets must be positive")
        if self.criterion_policy not in {"all_remaining", "branch_focus"}:
            raise ValueError("Unknown criterion policy")
        if self.criterion_policy == "branch_focus" and self.history != "reset":
            raise ValueError("branch_focus requires history=reset")
        if self.format_repair_policy not in {"generic", "compact_on_truncation"}:
            raise ValueError("Unknown format repair policy")
        if self.history not in {"retain", "reset"}:
            raise ValueError("Unknown history policy")
        if self.dependencies not in {"prefetch", "demand", "hybrid"}:
            raise ValueError("Unknown dependency policy")
        if self.source_presentation not in {"reconstruct", "prompt_only"}:
            raise ValueError("Unknown source presentation")
        if self.source_presentation == "prompt_only" and (
            self.strategy != "adaptive" or self.support_policy != "shared_full"
        ):
            raise ValueError("prompt_only requires adaptive strategy and shared_full support")
        if self.support_policy not in {"native", "shared_full"}:
            raise ValueError("Unknown support policy")
        if min(self.max_rounds, self.max_stagnation, self.max_tool_rounds) < 1:
            raise ValueError("Loop bounds must be positive")
        if self.max_format_repairs < 0 or self.stability_repeats < 2:
            raise ValueError("Invalid repair/replay limit")
        root = Path(self.project_root).resolve()
        target = (root / self.target_file).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise ValueError("Target must be a file inside the project")


def config_dict(config: RunConfig) -> dict[str, Any]:
    """Canonical config identity preserves historical all-remaining run IDs."""
    value = asdict(config)
    if value['criterion_policy'] == 'all_remaining':
        value.pop('criterion_policy')
    if value["format_repair_policy"] == "generic":
        value.pop("format_repair_policy")
    if value["source_presentation"] == "reconstruct":
        value.pop("source_presentation")
    return value


def project_hashes(root: Path) -> dict[str, str]:
    ignored = {
        ".git",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "artifacts",
    }
    hashes = {}
    for file in sorted(root.rglob("*")):
        relative = file.relative_to(root)
        if any(p in ignored or p.startswith(".env") for p in relative.parts):
            continue
        if file.is_file():
            if file.is_symlink():
                raise ValueError(f"Project symlink needs explicit preparation: {relative}")
            hashes[str(relative)] = sha256(file.read_bytes()).hexdigest()
    return hashes


def code_provenance() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[3]

    def git(*args: str) -> str:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else "unavailable"

    files = {
        str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
        for p in (root / "src").rglob("*.py")
    }
    return {
        "commit": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "diff_hash": sha256(git("diff", "HEAD").encode()).hexdigest(),
        "source_files": files,
    }


def extract_test(text: str) -> str:
    fenced = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.DOTALL)
    code = "\n\n".join(fenced) if fenced else text.strip()
    tree = ast.parse(code)
    if not any(
        isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
        for n in ast.walk(tree)
    ):
        raise ValueError("Response contains no test function")
    return code + "\n"


GET_INFO = {
    "type": "function",
    "name": "get_info",
    "description": "Read project-local symbol source.",
    "parameters": {
        "type": "object",
        "properties": {"module": {"type": "string"}, "symbol": {"type": "string"}},
        "required": ["module", "symbol"],
        "additionalProperties": False,
    },
    "strict": True,
}


class GenerationRun:
    def __init__(
        self,
        config: RunConfig,
        model: Model,
        output: Path,
        *,
        execution_semaphore: asyncio.Semaphore | None = None,
    ):
        config.validate()
        self.config, self.model, self.output = config, model, output
        self.root = Path(config.project_root).resolve()
        self.source = (self.root / config.target_file).read_text()
        self.runner = Runner(self.root, config.python, config.timeout, backend=config.backend)
        self.provider = StaticDependencyProvider(self.root)
        self.execution_semaphore = execution_semaphore or asyncio.Semaphore(1)
        self.run_id = stable_hash(config_dict(config))[:24]
        self.compressor: LLMLingua2Compressor | SubprocessLLMLingua2Compressor | None = None
        if config.compression:
            if config.compression_runtime:
                self.compressor = SubprocessLLMLingua2Compressor(
                    LLMLingua2Config(**config.compression), **config.compression_runtime
                )
            else:
                self.compressor = LLMLingua2Compressor(LLMLingua2Config(**config.compression))
        ledger = getattr(model, "ledger", None)
        if ledger:
            ledger.configure_run(
                self.run_id,
                max_usd=config.max_usd,
                max_tokens=config.max_tokens,
                max_calls=config.max_calls,
                wall_seconds=config.wall_seconds,
            )

    def scoped(self, coverage: Coverage) -> Coverage:
        node = select_target(ast.parse(self.source), self.config.qualname)
        start = min(
            [getattr(node, "lineno", 1), *[d.lineno for d in getattr(node, "decorator_list", [])]]
        )
        end = getattr(node, "end_lineno", len(self.source.splitlines()))
        universe = {
            t
            for t in coverage.universe
            if t.path == self.config.target_file and start <= t.line <= end
        }
        return Coverage(universe, coverage.covered & universe)

    async def _thread(self, function: Any, *args: Any) -> Any:
        async with self.execution_semaphore:
            worker = asyncio.create_task(asyncio.to_thread(function, *args))
            try:
                return await asyncio.shield(worker)
            except asyncio.CancelledError:
                # A thread cannot be cancelled; hold its slot until runner timeout/cleanup completes.
                while not worker.done():
                    try:
                        await asyncio.shield(worker)
                    except asyncio.CancelledError:
                        continue
                    except Exception:
                        break
                # Retrieve a possible worker exception without replacing cancellation.
                if not worker.cancelled():
                    worker.exception()
                raise

    async def execute(self, tests: dict[str, str], *, stable: bool) -> ExecutionResult:
        if stable:
            result = await self._thread(
                self.runner.stable_suite,
                tests,
                [self.config.target_file],
                self.config.stability_repeats,
            )
        else:
            result = await self._thread(self.runner.run, tests, [self.config.target_file])
        result.coverage = self.scoped(result.coverage)
        return result

    def check_universe(self, result: ExecutionResult, expected: Coverage, stage: str) -> None:
        """Do not admit or report measurements whose target set changed mid-run."""
        observed = result.coverage.universe
        if observed == expected.universe:
            return
        # Syntax/timeout failures may have no coverage report and cannot gain coverage.
        if not observed and result.outcome not in {"passed", "no_tests"}:
            return
        evidence = {
            "stage": stage,
            "expected_universe": Coverage(expected.universe).to_dict(),
            "execution": result.to_dict(),
            "reason": "coverage universe changed",
        }
        path = self.output / f"measurement-failure-{stage}-{stable_hash(evidence)[:16]}.json"
        if not path.exists():
            atomic_json(path, evidence)
        raise ValueError(f"Coverage universe changed during {stage}; measurement evidence saved")

    def active_context_target(
        self, coverage: Coverage
    ) -> tuple[str | None, set[Target], dict[str, Any]]:
        """Choose a prompt scope without changing the module's evaluation/budget unit."""
        missing = {t for t in coverage.missing if t.path == self.config.target_file}
        if self.config.qualname is not None:
            return (
                self.config.qualname,
                missing,
                {
                    "policy": "configured_callable",
                    "qualname": self.config.qualname,
                    "remaining_targets": len(missing),
                },
            )
        candidates: list[tuple[str, int, int, int]] = []

        def collect(body: list[ast.stmt], prefix: str = "") -> None:
            for node in body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
                    candidates.append(
                        (prefix + node.name, node.lineno, start, node.end_lineno or node.lineno)
                    )
                    # Nested definitions belong to their enclosing outer callable.
                elif isinstance(node, ast.ClassDef):
                    collect(node.body, prefix + node.name + ".")

        collect(ast.parse(self.source).body)
        outside = {
            t for t in missing if not any(start <= t.line <= end for _, _, start, end in candidates)
        }
        policy = "most_remaining_targets_then_source_line"
        if outside or not missing or not candidates:
            reason = "outside_callable_targets" if outside else "no_remaining_callable_targets"
            return (
                None,
                missing,
                {
                    "policy": policy,
                    "qualname": None,
                    "fallback_reason": reason,
                    "remaining_targets": len(missing),
                    "outside_callable_targets": Coverage(outside).to_dict()["universe"],
                },
            )
        ranked = [
            (sum(start <= t.line <= end for t in missing), line, name, start, end)
            for name, line, start, end in candidates
        ]
        count, line, name, start, end = min(ranked, key=lambda item: (-item[0], item[1]))
        scoped_missing = {t for t in missing if start <= t.line <= end}
        qualname = f"{name}@{line}"
        return (
            qualname,
            scoped_missing,
            {
                "policy": policy,
                "qualname": qualname,
                "start_line": start,
                "end_line": end,
                "remaining_targets": count,
                "module_remaining_targets": len(missing),
            },
        )

    def prompt(self, coverage: Coverage, *, requested: set[Target] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        active_qualname, active_missing, selection = self.active_context_target(coverage)
        if requested is not None:
            if not requested <= active_missing:
                raise ValueError("Focused criteria must remain in the active callable")
            active_missing = requested
        if self.config.source_presentation == "prompt_only":
            # Selection remains guidance; this arm shows every original module byte.
            reference = build_context(self.source, active_qualname, active_missing, "full",
                                      path=self.config.target_file)
            lines = list(range(1, len(self.source.splitlines()) + 1))
            statements = sorted({node.lineno for node in ast.walk(ast.parse(self.source))
                                 if isinstance(node, ast.stmt)})
            view = ContextView(self.source, self.config.strategy, lines,
                               sha256(self.source.encode()).hexdigest(), metadata={
                "source_presentation": "prompt_only", "source_scope": "module",
                "renderer": "verbatim_original_module_v1", "path": self.config.target_file,
                "qualname": None, "selected_guidance_qualname": active_qualname,
                "line_map": lines, "original_statement_lines": statements,
                "retained_statement_lines": statements, "proposal_used": False,
                "support_context": reference.metadata['support_context'],
                "support_line_map": reference.metadata['support_line_map'],
                "support_redundancy": "shared_full support may repeat original module lines",
            })
        else:
            view = build_context(
                self.source,
                active_qualname,
                active_missing,
                "full" if self.config.strategy == "llmlingua2" else self.config.strategy,
                path=self.config.target_file,
            )
        if self.config.support_policy == "shared_full":
            # A controlled code-elimination comparison holds surrounding support
            # fixed. Dependency lookup below also uses the full original target.
            reference = build_context(
                self.source, active_qualname, active_missing, "full",
                path=self.config.target_file,
            )
            for key in ("support_context", "support_line_map"):
                view.metadata[key] = reference.metadata[key]
            view.metadata["support_policy"] = "shared_full"
        if self.config.strategy == "llmlingua2":
            assert self.compressor is not None
            view = self.compressor.compress(view)
        bundle = self.provider.provide(
            self.config.target_file, active_qualname, self.config.dependencies
        )
        anchors = (target_anchors(self.source, active_missing, self.config.target_file)
                   if active_qualname is not None and coverage.covered else None)
        targets = render_targets(active_missing, self.config.target_file, anchors=anchors)
        module = self.config.module_name or self.config.target_file.removeprefix(
            "src/"
        ).removesuffix(".py").replace("/", ".")
        if module.endswith(".__init__"):
            module = module.removesuffix(".__init__")
        instructions = (
            "Generate executable pytest tests for the ORIGINAL project. Reply with only Python code "
            "or a Python fenced block. Import the original module; never paste/reimplement the SUT. "
            "Keep meaningful assertions. Do not modify source files or access network. "
            "The view is a possibly incomplete prompt-only excerpt, not executable replacement code. "
            "Use the remaining line/branch targets to seek new coverage. "
            "Branch pairs are [source line, destination line]; nonpositive destinations denote exits. "
            "Tests run in fresh processes."
        )
        if anchors is not None:
            instructions += (
                " original_source_at_targets quotes the ORIGINAL physical lines at the remaining "
                "targets and positive branch destinations. Use these anchors to locate the target; "
                "rendered excerpt line numbers differ. Omitted paths are unspecified; do not infer "
                "their return values from the excerpt."
            )
        content = (
            f"Module: {module}\nTarget: {active_qualname or '<module>'}\n"
            f"Remaining original targets: {targets}\n"
            f"Module/class support:\n{view.metadata.get('support_context', '')}\n"
            f"Source view:\n{view.text}\nDependency summary:\n{bundle.text}"
        )
        return [
            {"role": "system", "content": instructions},
            {"role": "user", "content": content},
        ], {
            **({"source_presentation": "prompt_only", "source_scope": "module"}
               if self.config.source_presentation == "prompt_only" else {}),
            "target_encoding": "compact_v3_anchors" if anchors is not None else "compact_v2",
            "target_anchors": anchors,
            "view": asdict(view),
            "active_target": selection,
            "dependencies": {
                "mode": bundle.mode,
                "encoding": "compact_json_v1",
                "records": [r.to_dict() for r in bundle.records],
                "missing": bundle.missing,
            },
        }

    def focus_context(self, state: dict[str, Any], reason: str, *, rotate: bool = False) -> bool:
        coverage = Coverage.from_dict(state['coverage'])
        _, missing, _ = self.active_context_target(coverage)
        groups = state['criterion_groups']
        current = Target(**groups['current']) if groups['current'] else None
        chosen = choose_criterion(missing, groups['attempts'], exclude=current if rotate else None)
        if rotate and (chosen is None or chosen == current):
            return False
        groups['enabled'] = True
        groups['current'] = chosen.to_dict() if chosen else None
        groups['consecutive_failures'] = 0
        requested = {chosen} if chosen else missing
        messages, context = self.prompt(coverage, requested=requested)
        context.update(requested_targets=Coverage(requested).to_dict()['universe'],
                       coverage_snapshot=coverage.to_dict(), generation_round=state['round'],
                       reason=reason)
        state['archived_sessions'].append({'messages': state['messages'],
                                          'context_index': len(state['contexts']) - 1,
                                          'reason': reason, 'generation_round': state['round']})
        state['contexts'].append(context)
        state['messages'] = messages
        state['session'] += 1
        state['tool_rounds'] = 0
        return True

    def save(self, store: RunStore, state: dict[str, Any]) -> None:
        if isinstance(self.model, ReplayModel):
            state["replay_index"] = self.model.index
        store.save(state)

    async def run(self) -> dict[str, Any]:
        invocation_started = time.time()
        fingerprints = {
            "config": stable_hash(config_dict(self.config)),
            "project": project_hashes(self.root),
            "generator": code_provenance(),
        }
        # Environment identity follows the chosen SUT interpreter, not the orchestrator.
        env = subprocess.run(
            [self.config.python, "-m", "pip", "freeze", "--all"],
            capture_output=True,
            text=True,
            check=True,
        )
        interpreter = subprocess.run(
            [
                self.config.python,
                "-c",
                "import sys,platform; print(sys.version); print(platform.platform())",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        conda_metadata = Path(self.config.python).resolve().parent.parent / "conda-meta"
        conda_records = {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in sorted(conda_metadata.glob("*.json"))
        }
        fingerprints["environment"] = stable_hash(
            {"pip": env.stdout.splitlines(), "python": interpreter.stdout, "conda": conda_records}
        )
        with RunStore(self.output) as store:
            state = store.load()
            if state:
                if state["fingerprints"] != fingerprints:
                    raise ValueError("Resume refused: source/config/code/environment changed")
                if state.get("result"):
                    atomic_json(self.output / "result.json", state["result"])
                    atomic_json(self.output / "accepted_suite.json", state["suite"])
                    return dict(state["result"])
                if isinstance(self.model, ReplayModel):
                    self.model.index = state["replay_index"]
                recover = getattr(self.model, "recover", None)
                if recover:
                    recover(self.run_id)
            else:
                universe = self.scoped(
                    await self._thread(self.runner.probe, [self.config.target_file])
                )
                if not universe.universe:
                    raise ValueError("No executable coverage targets")
                initial = self.config.initial_tests or {}
                baseline = await self.execute(initial, stable=True) if initial else None
                if baseline:
                    self.check_universe(baseline, universe, "initial_suite")
                if baseline and baseline.outcome != "passed":
                    raise ValueError(f"Initial suite invalid: {baseline.outcome}")
                coverage = baseline.coverage if baseline else universe
                messages, context = self.prompt(coverage)
                if self.config.history_seed:
                    messages = [messages[0], *self.config.history_seed, messages[1]]
                state = {
                    "run_id": self.run_id,
                    "fingerprints": fingerprints,
                    "config": config_dict(self.config),
                    "round": 0,
                    "session": 0,
                    "stagnation": 0,
                    "format_errors": 0,
                    "tool_rounds": 0,
                    "suite": initial.copy(),
                    "initial_coverage": coverage.to_dict(),
                    "coverage": coverage.to_dict(),
                    "messages": messages,
                    "contexts": [context],
                    "candidates": [],
                    "pending": None,
                    "started_at": invocation_started,
                    "initialization_seconds": time.time() - invocation_started,
                }
                if self.config.criterion_policy == "branch_focus":
                    state['criterion_groups'] = initial_group_state()
                    state['archived_sessions'] = []
                    _, requested, _ = self.active_context_target(coverage)
                    context.update(requested_targets=Coverage(requested).to_dict()['universe'],
                                   coverage_snapshot=coverage.to_dict(), generation_round=0,
                                   reason='initial')
                atomic_json(self.output / "config.json", config_dict(self.config))
                self.save(store, state)
            stop = "round_limit"
            while state["round"] < self.config.max_rounds:
                coverage = Coverage.from_dict(state["coverage"])
                if time.time() - state["started_at"] >= self.config.wall_seconds:
                    stop = "wall_budget"
                    break
                if not coverage.missing:
                    stop = "targets_complete"
                    break
                if state["stagnation"] >= self.config.max_stagnation:
                    stop = "stagnation"
                    break
                if state["pending"] is None:
                    try:
                        reply = await self.model.generate(
                            state["messages"],
                            run_id=self.run_id,
                            tools=[GET_INFO]
                            if self.config.dependencies in {"demand", "hybrid"}
                            else None,
                            sampling=state["format_errors"] > 0,
                            purpose="format_repair" if state["format_errors"] else "generation",
                        )
                    except BudgetExhausted:
                        stop = "budget"
                        break
                    except ProviderFailure as error:
                        stop = (
                            "prompt_rejected"
                            if error.code == "invalid_prompt"
                            else "provider_error"
                        )
                        state["provider_failure"] = {
                            "http_status": error.status,
                            "request_id": error.request_id,
                            "code": error.code,
                        }
                        self.save(store, state)
                        break
                    state["pending"] = {
                        "text": reply.text,
                        "tool_calls": reply.tool_calls,
                        "usage": asdict(reply.usage),
                        "raw": reply.raw,
                    }
                    self.save(store, state)
                pending = state["pending"]
                termination = response_termination(pending.get("raw") or {})
                incomplete = (self.config.format_repair_policy == "compact_on_truncation"
                              and termination["status"] == "incomplete")
                if incomplete and termination["incomplete_reason"] != "max_output_tokens":
                    stop = "provider_incomplete"
                    state["provider_failure"] = {
                        "http_status": 200, "code": termination["incomplete_reason"],
                        "response_termination": termination,
                    }
                    self.save(store, state)
                    break
                if pending["tool_calls"] and not incomplete:
                    state["tool_rounds"] += 1
                    if state["tool_rounds"] > self.config.max_tool_rounds:
                        stop = "tool_limit"
                        break
                    for call in pending["tool_calls"]:
                        # Retain Responses function-call items and matching outputs verbatim.
                        state["messages"].append(call)
                        try:
                            if call["name"] != "get_info":
                                raise ValueError("Unknown tool")
                            arguments = json.loads(call["arguments"])
                            record = self.provider.lookup(arguments["module"], arguments["symbol"])
                            value = record.to_dict()
                        except (ValueError, KeyError, LookupError, OSError, SyntaxError) as error:
                            value = {"error": str(error)}
                        state["messages"].append(
                            {
                                "type": "function_call_output",
                                "call_id": call["call_id"],
                                "output": json.dumps(value),
                            }
                        )
                    state["pending"] = None
                    self.save(store, state)
                    continue
                state["messages"].append({"role": "assistant", "content": pending["text"]})
                round_id = state["round"]
                candidate: dict[str, Any] = {
                    "round": round_id,
                    "session": state["session"],
                    "usage": pending["usage"],
                    "accepted": False,
                    "elapsed": time.time() - state["started_at"],
                }
                if self.config.format_repair_policy == "compact_on_truncation":
                    candidate["response_termination"] = termination
                try:
                    if incomplete:
                        raise ValueError("Provider response incomplete: " + str(termination["incomplete_reason"]))
                    code = extract_test(pending["text"])
                except (SyntaxError, ValueError) as error:
                    state["format_errors"] += 1
                    candidate.update(outcome="syntax", error=str(error))
                    feedback = f"Formatting failure: {error}. Return complete pytest Python code."
                    if incomplete and termination["incomplete_reason"] == "max_output_tokens":
                        feedback = (
                            "The previous response exceeded the output token limit. Return one short, "
                            "complete top-level pytest test function with only necessary imports/helpers, "
                            "focused on one currently requested behavior. Do not reproduce the large "
                            "module or continue the truncated text. Keep within the unchanged output "
                            "limit. All remaining coverage goals still apply to later attempts."
                        )
                else:
                    state["format_errors"] = 0
                    file_index = round_id
                    name = f"test_generated_{file_index:04d}.py"
                    while name in state["suite"]:
                        file_index += 1
                        name = f"test_generated_{file_index:04d}.py"
                    candidate["filename"] = name
                    candidate["code"] = code
                    candidate["assertion_count"] = sum(
                        isinstance(n, ast.Assert) for n in ast.walk(ast.parse(code))
                    )
                    result = await self.execute({name: code}, stable=False)
                    self.check_universe(result, coverage, f"candidate_{round_id}")
                    candidate["execution"] = result.to_dict()
                    candidate["outcome"] = result.outcome
                    # Keep original candidate validity and code intact. A selected
                    # test subset is a separate admission artifact, never a passed
                    # relabelling of the model's failing candidate.
                    admission_result = result
                    admission_code = code
                    if result.outcome != "passed":
                        salvage = salvage_candidate(code, result, name)
                        candidate["salvage"] = salvage
                        if salvage["eligible"]:
                            admission_code = salvage["code"]
                            admission_result = await self.execute(
                                {name: admission_code}, stable=False
                            )
                            self.check_universe(
                                admission_result, coverage, f"salvage_{round_id}"
                            )
                            candidate["salvage_execution"] = admission_result.to_dict()
                    gain = admission_result.coverage.covered - coverage.covered
                    if admission_result.outcome == "passed" and gain:
                        proposed = {**state["suite"], name: admission_code}
                        replay = await self.execute(proposed, stable=True)
                        self.check_universe(replay, coverage, f"admission_{round_id}")
                        candidate["suite_replay"] = replay.to_dict()
                        if (
                            replay.outcome == "passed"
                            and coverage.covered <= replay.coverage.covered
                            and replay.coverage.covered - coverage.covered
                        ):
                            state["suite"] = proposed
                            state["coverage"] = replay.coverage.to_dict()
                            candidate["accepted"] = True
                            candidate["admission_code"] = admission_code
                            candidate["admission_policy"] = (
                                "passing_test_subset_v1" if admission_code != code
                                else "whole_candidate"
                            )
                            candidate["admission_assertion_count"] = sum(
                                isinstance(n, ast.Assert)
                                for n in ast.walk(ast.parse(admission_code))
                            )
                            accepted_gain = replay.coverage.covered - coverage.covered
                            candidate["gain"] = Coverage(accepted_gain, accepted_gain).to_dict()
                    feedback = (
                        "Candidate passed but no stable new coverage."
                        if result.outcome == "passed"
                        else f"Execution {result.outcome}:\n{result.stdout}\n{result.stderr}"
                    )
                state["round"] += 1
                state["pending"] = None
                candidate["elapsed"] = time.time() - state["started_at"]
                candidate["coverage_after"] = state["coverage"]
                ledger = getattr(self.model, "ledger", None)
                if ledger:
                    snapshot = ledger.snapshot()
                    own = {
                        k: v for k, v in snapshot["requests"].items() if v["run_id"] == self.run_id
                    }
                    candidate["budget_after"] = ledger.totals(
                        {"limits": snapshot["limits"], "requests": own}
                    )
                state["candidates"].append(candidate)
                if self.config.criterion_policy == 'branch_focus':
                    completed_attempt(state['criterion_groups'], accepted=candidate['accepted'],
                                      executed='execution' in candidate)
                if candidate["accepted"]:
                    state["stagnation"] = 0
                    state["tool_rounds"] = 0
                    if self.config.criterion_policy == 'branch_focus':
                        self.focus_context(state, 'coverage_gain')
                    else:
                        updated = Coverage.from_dict(state["coverage"])
                        messages, context = self.prompt(updated)
                        state["contexts"].append(context)
                        if self.config.history == "reset":
                            state["session"] += 1
                            state["messages"] = messages
                        else:
                            state["messages"].append(
                                {"role": "user", "content": messages[1]["content"]}
                            )
                else:
                    state["stagnation"] += 1
                    state["messages"].append({"role": "user", "content": feedback})
                    if (self.config.criterion_policy == 'branch_focus'
                            and state['criterion_groups']['enabled']
                            and state['criterion_groups']['consecutive_failures'] >= 2
                            and state['stagnation'] < self.config.max_stagnation
                            and state['round'] < self.config.max_rounds):
                        self.focus_context(state, 'criterion_rotation', rotate=True)
                self.save(store, state)
                store.event(
                    "candidate",
                    run_id=self.run_id,
                    round=round_id,
                    accepted=candidate["accepted"],
                    outcome=candidate["outcome"],
                )
                if state["format_errors"] > self.config.max_format_repairs:
                    stop = "format_limit"
                    break
            if not Coverage.from_dict(state["coverage"]).missing:
                stop = "targets_complete"
            # Final metric is a fresh whole-suite replay, never a union of candidate coverage.
            final = await self.execute(state["suite"], stable=True) if state["suite"] else None
            if final:
                self.check_universe(
                    final, Coverage.from_dict(state["initial_coverage"]), "final_suite"
                )
            final_coverage = (
                final.coverage
                if final and final.outcome == "passed"
                else Coverage(Coverage.from_dict(state["initial_coverage"]).universe, set())
            )
            final_ok = not state["suite"] or (final is not None and final.outcome == "passed")
            result_dict = {
                "schema_version": 1,
                "run_id": self.run_id,
                "config": config_dict(self.config),
                "fingerprints": fingerprints,
                "stop_reason": stop,
                "provider_failure": state.get("provider_failure"),
                "valid": final_ok,
                "coverage": final_coverage.to_dict(),
                "initial_coverage": state["initial_coverage"],
                "final_execution": final.to_dict() if final else None,
                "candidates": state["candidates"],
                "contexts": state["contexts"],
                "accepted_count": sum(c["accepted"] for c in state["candidates"]),
                "wall_seconds": time.time() - state["started_at"],
                "initialization_seconds": state.get("initialization_seconds"),
                "wall_overrun_seconds": max(
                    0.0, time.time() - state["started_at"] - self.config.wall_seconds
                ),
                "timing_scope": "task invocation through final stable replay; includes initialization and any resume downtime; queue wait excluded",
            }
            result_dict = json.loads(json.dumps(result_dict))
            state["result"] = result_dict
            self.save(store, state)
            atomic_json(self.output / "result.json", result_dict)
            atomic_json(self.output / "accepted_suite.json", state["suite"])
            return result_dict
