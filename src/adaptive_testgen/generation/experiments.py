"""Explicit independent experiment matrix and same-state history interventions."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from adaptive_testgen.generation.engine import (
    GET_INFO,
    GenerationRun,
    RunConfig,
    config_dict,
    project_hashes,
)
from adaptive_testgen.generation.models import Model, ReplayModel
from adaptive_testgen.schema import Coverage, stable_hash


def expand_matrix(
    base: RunConfig, variants: list[dict[str, Any]], *, repeats: int, budgets_usd: list[float]
) -> list[dict[str, Any]]:
    if repeats < 1 or not budgets_usd or any(b <= 0 for b in budgets_usd):
        raise ValueError("Positive repeats and budgets required")
    result = []
    for variant in variants:
        settings = {k: v for k, v in variant.items() if k != "name"}
        for repeat in range(repeats):
            for budget in budgets_usd:
                config = replace(
                    base, **settings, repeat=repeat, max_usd=budget, budget_label=f"usd-{budget:g}"
                )
                config.validate()
                result.append(config_dict(config))
    ids = [stable_hash(row) for row in result]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate experiment cells")
    return result


class ModelTokenizer:
    """Official tiktoken mapping or explicitly named encoding; backend equality is separate."""

    def __init__(self, model: str, encoding: str | None = None):
        import tiktoken

        self.model = model
        if encoding is None:
            try:
                self.encoding = tiktoken.encoding_for_model(model)
            except KeyError as exc:
                raise ValueError("Unknown model tokenizer; supply explicit encoding and calibrate backend usage") from exc
            self.mapping = "official_tiktoken_model_mapping"
        else:
            self.encoding = tiktoken.get_encoding(encoding)
            self.mapping = "explicit_encoding_requires_backend_calibration"
        self.version = tiktoken.__version__

    def count(self, text: str) -> int:
        return len(self.encoding.encode(text, disallowed_special=()))

    def match(self, text: str, count: int) -> tuple[str, dict[str, Any]]:
        if count < 1:
            raise ValueError("A nonempty historical transcript is required")
        tokens = self.encoding.encode(text, disallowed_special=())
        retained = min(count, len(tokens))
        while retained:
            try:
                result = self.encoding.decode(tokens[:retained], errors="strict")
                if self.count(result) <= count:
                    break
            except UnicodeDecodeError:
                pass
            retained -= 1
        else:
            result = ""
        original_count = self.count(result)
        # Padding is deliberately visible, never mistaken for more source evidence.
        for _ in range(count + 2):
            remaining = count - self.count(result)
            if remaining == 0:
                return result, {"original_tokens": len(tokens), "retained_tokens": original_count,
                                "padding_tokens": count - original_count,
                                "truncated": retained < len(tokens),
                                "risk": "Truncation may cut source/targets; repeated x padding is semantically inert only by assumption"}
            padded = result + " x" * remaining
            if self.count(result) < self.count(padded) <= count:
                result = padded
                continue
            for padding in (" x", "\n", " .", " 0", "\n#"):
                delta = self.count(result + padding) - self.count(result)
                if 0 < delta <= remaining:
                    result += padding
                    break
            else:
                raise ValueError("Cannot exactly match this encoding without altering historical text")
        raise ValueError("Token matching did not converge")


def _checkpoint_fork(checkpoint: Path) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    envelope = json.loads(checkpoint.read_text())
    state = envelope["state"]
    if envelope.get("sha256") != stable_hash(state):
        raise ValueError("Checkpoint checksum mismatch")
    if state.get("pending"):
        raise ValueError("Fork only at a committed state without a pending response")
    if state.get("result") and not state["result"].get("valid", False):
        raise ValueError("Invalid final suite cannot supply a trusted common starting state")
    state = json.loads(json.dumps(state))
    messages = state["messages"]
    candidates = state.get("candidates", [])
    fork_round = state.get("round", len(candidates)) - 1
    derived = False
    if not Coverage.from_dict(state["coverage"]).missing:
        choices = [candidate for candidate in candidates if candidate.get("accepted")
                   and candidate.get("suite_replay", {}).get("outcome") == "passed"
                   and Coverage.from_dict(candidate["suite_replay"]["coverage"]).missing]
        if not choices:
            raise ValueError("Completed coverage has no meaningful incomplete accepted prefix to fork")
        chosen = choices[-1]
        fork_round = chosen["round"]
        accepted_names = {c.get("filename", f"test_generated_{c['round']:04d}.py") for c in candidates
                          if c.get("accepted") and c["round"] <= fork_round}
        initial = state["config"].get("initial_tests") or {}
        state["suite"] = {**initial, **{name: state["suite"][name] for name in accepted_names}}
        state["coverage"] = chosen["suite_replay"]["coverage"]
        derived = True
    # Only actual retained message items are used. Reset checkpoints cannot reconstruct
    # lost history from candidate code without changing what the model actually saw.
    assistant_positions = [i for i, item in enumerate(messages)
                           if item.get("role") == "assistant" and isinstance(item.get("content"), str)]
    required = fork_round + 1
    if required < 1 or len(assistant_positions) < required:
        raise ValueError("Checkpoint does not retain the real historical messages; use a retain-history snapshot")
    historical = messages[:assistant_positions[required - 1] + 1]
    historical = [item for item in historical if item.get("role") != "system"]
    allowed_types = {"function_call", "function_call_output"}
    if any(not (item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str))
           and item.get("type") not in allowed_types for item in historical):
        raise ValueError("Unsupported historical item; normalization must be explicit")
    return state, historical, {"source_checkpoint_hash": envelope["sha256"],
                               "derived_incomplete_prefix": derived, "fork_after_round": fork_round,
                               "historical_messages_hash": stable_hash(historical)}


def history_interventions(checkpoint: Path, *, model_name: str,
                          encoding_name: str | None = None) -> dict[str, Any]:
    """Prepare three same-state forks from real retained checkpoint messages.

    History/relevant arms each add one plain user transcript message. Their local text
    token counts match; only paid, separately authorized calibration can verify actual
    API input usage. No model is called by preparation.
    """
    state, historical, provenance = _checkpoint_fork(checkpoint)
    base = RunConfig(**state["config"])
    recorded_project = state.get("fingerprints", {}).get("project")
    if recorded_project is not None and project_hashes(Path(base.project_root)) != recorded_project:
        raise ValueError("Original project differs from the checkpoint")
    base = replace(base, initial_tests=state["suite"], history_seed=None, intervention=None)
    coverage = Coverage.from_dict(state["coverage"])
    context_messages, context = GenerationRun(base, ReplayModel([]), checkpoint.parent).prompt(coverage)
    # This is a transcript augmentation experiment, not a claim of native role equivalence.
    transcript = json.dumps(historical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    tokenizer = ModelTokenizer(model_name, encoding_name)
    count = tokenizer.count(transcript)
    relevant_source = "Current relevant source and remaining original coverage targets:\n" + context_messages[1]["content"]
    relevant, transform = tokenizer.match(relevant_source, count)
    seeds = {"clean": [], "history": [{"role": "user", "content": transcript}],
             "relevant": [{"role": "user", "content": relevant}]}
    runs = [config_dict(replace(base, history_seed=seed, intervention=label)) for label, seed in seeds.items()]
    return {**provenance, "common_suite_hash": stable_hash(state["suite"]),
            "common_coverage": state["coverage"], "common_coverage_hash": stable_hash(state["coverage"]),
            "historical_messages": historical, "normalization": "canonical_json_transcript_in_one_user_message",
            "relevant_source": relevant_source, "context": context,
            "base_messages": context_messages, "runs": runs, "interventions": list(seeds),
            "token_matching": {"model": model_name, "encoding": tokenizer.encoding.name,
                               "tiktoken_version": tokenizer.version, "mapping": tokenizer.mapping,
                               "history_text_tokens": count, "relevant_text_tokens": tokenizer.count(relevant),
                               "local_text_match": tokenizer.count(relevant) == count,
                               "backend_input_match": "unverified", "transform": transform,
                               "causal_claim_ready": False}}


async def calibrate_history_interventions(bundle: dict[str, Any], model: Model) -> dict[str, Any]:
    """Explicitly invoked paid-capable calibration through the canonical model/ledger.

    This sends the exact first experimental messages, not an extra 'reply OK' prompt.
    Caller supplies the configured canonical model and existing shared budget ledger.
    """
    if getattr(model, "model", None) != bundle["token_matching"]["model"]:
        raise ValueError("Calibration model must match the selected tokenizer model")
    rows = {row["intervention"]: row for row in bundle["runs"]}
    records: list[dict[str, Any]] = []
    for label in ("history", "relevant"):
        config = RunConfig(**rows[label])
        run_id = "calibration-" + stable_hash({"bundle": bundle, "arm": label})[:24]
        ledger = getattr(model, "ledger", None)
        if ledger is not None:
            ledger.configure_run(run_id, max_usd=config.max_usd, max_tokens=config.max_tokens,
                                 max_calls=config.max_calls, wall_seconds=config.wall_seconds)
        messages = [bundle["base_messages"][0], *(config.history_seed or []), bundle["base_messages"][1]]
        tools = [GET_INFO] if config.dependencies in {"demand", "hybrid"} else None
        reply = await model.generate(messages, run_id=run_id, purpose="history_token_calibration", tools=tools)
        records.append({"arm": label, "run_id": run_id, "messages_hash": stable_hash(messages),
                        "tools_hash": stable_hash(tools), "usage": asdict(reply.usage),
                        "reply_hash": stable_hash(reply.raw or reply.text)})
    a, b = [record["usage"]["input_tokens"] for record in records]
    return {"bundle_hash": stable_hash(bundle), "requests": records,
            "model": getattr(model, "model", "unverified_model_identity"),
            "backend_input_match": "observed_pair_equal" if a > 0 and a == b else "not_equal_or_missing_usage",
            "causal_claim_ready": False,
            "scope": "Single paired input-usage calibration only; outcome trials and independent repeats still required"}


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Prepare offline, real-history same-state interventions")
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--encoding")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    bundle = history_interventions(args.checkpoint, model_name=args.model, encoding_name=args.encoding)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(bundle, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(f"Prepared {args.output}; local tokens matched; backend input usage UNVERIFIED")


if __name__ == "__main__":
    main()
