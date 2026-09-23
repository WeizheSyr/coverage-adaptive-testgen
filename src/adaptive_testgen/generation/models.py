from __future__ import annotations

import asyncio
import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any, Protocol

import httpx
from aiolimiter import AsyncLimiter

from adaptive_testgen.runtime.budget import BudgetLedger
from adaptive_testgen.runtime.storage import atomic_json
from adaptive_testgen.schema import ModelReply, Usage, stable_hash


class ProviderFailure(RuntimeError):
    """Audited provider failure; credentials and provider prose stay out of task errors."""

    def __init__(self, status: int, request_id: str, code: str | None = None):
        self.status, self.request_id, self.code = status, request_id, code
        super().__init__(f"OpenAI HTTP {status}; request {request_id}")


def provider_failure(record: dict[str, Any]) -> ProviderFailure:
    error = record.get("provider_error", {}).get("error", {})
    code = error.get("code") if isinstance(error, dict) else None
    return ProviderFailure(record["http_status"], record["request_id"], code)


def decode_usage(raw: dict[str, Any]) -> Usage:
    usage = raw.get("usage")
    if not isinstance(usage, dict):
        raise ValueError("Response lacks valid usage")
    inputs = usage.get("input_tokens_details") or {}
    outputs = usage.get("output_tokens_details") or {}
    return Usage(
        input_tokens=usage["input_tokens"],
        output_tokens=usage["output_tokens"],
        cached_tokens=inputs.get("cached_tokens", 0),
        cache_write_tokens=inputs.get("cache_write_tokens", 0),
        reasoning_tokens=outputs.get("reasoning_tokens", 0),
    )


def response_termination(raw: dict[str, Any]) -> dict[str, str | None]:
    """Read provider termination evidence; absent legacy metadata stays unknown."""
    status = raw.get('status')
    details = raw.get('incomplete_details')
    reason = details.get('reason') if isinstance(details, dict) else None
    return {'status': status if isinstance(status, str) else None,
            'incomplete_reason': reason if isinstance(reason, str) else None}


class Model(Protocol):
    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        run_id: str,
        purpose: str = "generation",
        tools: list[dict[str, Any]] | None = None,
        sampling: bool = False,
    ) -> ModelReply: ...


class ReplayModel:
    """Deterministic offline responses; index is externally checkpointable."""

    def __init__(self, replies: list[str | ModelReply], *, index: int = 0):
        self.replies = replies
        self.index = index
        self.requests: list[dict[str, Any]] = []

    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        run_id: str,
        purpose: str = "generation",
        tools: list[dict[str, Any]] | None = None,
        sampling: bool = False,
    ) -> ModelReply:
        self.requests.append(
            {
                "messages": json.loads(json.dumps(messages)),
                "run_id": run_id,
                "purpose": purpose,
                "tools": tools,
                "sampling": sampling,
            }
        )
        if self.index >= len(self.replies):
            raise RuntimeError("Replay exhausted")
        reply = self.replies[self.index]
        self.index += 1
        return ModelReply(reply) if isinstance(reply, str) else reply


class OpenAIResponsesModel:
    """Official endpoint; every HTTP attempt is reserved, persisted and accounted.

    An uncertain HTTP outcome is retained as unknown spending, never zero cost.
    Conversation state is sent explicitly, with store=false and no previous_response_id.
    """

    def __init__(
        self,
        ledger: BudgetLedger,
        audit_dir: Path,
        *,
        model: str = "gpt-6-luna",
        reasoning: str = "none",
        max_output_tokens: int = 2048,
        concurrency: int = 2,
        rpm: int = 60,
        tpm: int = 200000,
        retries: int = 2,
        timeout: float = 90,
        client: httpx.AsyncClient | None = None,
    ):
        if ledger.prices.model != model:
            raise ValueError("Model differs from budget price snapshot")
        if min(max_output_tokens, concurrency, rpm, tpm) <= 0:
            raise ValueError("Model limits must be positive")
        self.ledger, self.audit_dir = ledger, audit_dir
        self.model, self.reasoning, self.max_output_tokens = model, reasoning, max_output_tokens
        self.semaphore = asyncio.Semaphore(concurrency)
        self.rpm, self.tpm = AsyncLimiter(rpm, 60), AsyncLimiter(tpm, 60)
        self.retries, self.timeout = retries, timeout
        self.client = client
        self.audit_dir.mkdir(parents=True, exist_ok=True)

    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        run_id: str,
        purpose: str = "generation",
        tools: list[dict[str, Any]] | None = None,
        sampling: bool = False,
    ) -> ModelReply:
        # No hidden server-side history; retain/reset is controlled by the caller.
        payload: dict[str, Any] = {
            "model": self.model,
            "input": messages,
            "store": False,
            "reasoning": {"effort": self.reasoning},
            "max_output_tokens": self.max_output_tokens,
        }
        if sampling:
            if self.reasoning != "none":
                raise ValueError(
                    "Sampling fallback requires an explicitly supported non-reasoning config"
                )
            payload.update(temperature=0.7, top_p=0.95)
        elif self.reasoning == "none":
            payload["temperature"] = 0
        if tools:
            payload["tools"] = tools
        operation_id = stable_hash({"run_id": run_id, "purpose": purpose, "payload": payload})
        # Reuse a response already durably received for this logical operation after a crash.
        # This does not retry unknown requests for free or claim exactly-once network delivery.
        for file in sorted(self.audit_dir.glob("*.json")):
            saved = json.loads(file.read_text())
            if saved.get("operation_id") == operation_id and saved.get("http_status") in (
                400,
                401,
                403,
                404,
                422,
            ):
                raise provider_failure(saved)
            if saved.get("operation_id") == operation_id and "response" in saved:
                try:
                    recovered_usage = decode_usage(saved["response"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    self.ledger.unknown(saved["request_id"])
                    continue
                self.ledger.settle(saved["request_id"], recovered_usage)
                saved.update(status="completed", usage=asdict(recovered_usage))
                atomic_json(file, saved)
                raw = saved["response"]
                text = "\n".join(
                    c["text"]
                    for item in raw.get("output", [])
                    for c in item.get("content", [])
                    if c.get("type") == "output_text"
                )
                calls = [
                    item for item in raw.get("output", []) if item.get("type") == "function_call"
                ]
                return ModelReply(text, recovered_usage, calls, raw)
        # UTF-8 bytes + framing is a conservative text-token bound (no image inputs).
        input_bound = len(json.dumps(payload, ensure_ascii=False).encode()) + 512
        if input_bound > 272000:
            raise ValueError("Short-context price guard: request bound exceeds 272K tokens")
        if input_bound + self.max_output_tokens > self.tpm.max_rate:
            raise ValueError("Request exceeds configured per-minute token capacity")
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        async with self.semaphore:
            for attempt in range(self.retries + 1):
                await self.rpm.acquire()
                await self.tpm.acquire(input_bound + self.max_output_tokens)
                request_id = self.ledger.reserve(
                    input_bound, self.max_output_tokens, purpose=purpose, run_id=run_id
                )
                log = self.audit_dir / f"{request_id}.json"
                record: dict[str, Any] = {
                    "request_id": request_id,
                    "operation_id": operation_id,
                    "run_id": run_id,
                    "purpose": purpose,
                    "attempt": attempt,
                    "request": payload,
                    "status": "pending",
                }
                atomic_json(log, record)
                try:
                    if self.client is None:
                        async with httpx.AsyncClient(
                            timeout=self.timeout, trust_env=False
                        ) as client:
                            response = await client.post(
                                "https://api.openai.com/v1/responses",
                                headers={"Authorization": f"Bearer {key}"},
                                json=payload,
                            )
                    else:
                        response = await self.client.post(
                            "https://api.openai.com/v1/responses",
                            headers={"Authorization": f"Bearer {key}"},
                            json=payload,
                        )
                    if response.is_error:
                        self.ledger.unknown(request_id)
                        try:
                            error = json.loads(response.text.replace(key, "[REDACTED]"))
                        except ValueError:
                            error = {"message": "Non-JSON provider error response"}
                        record.update(
                            status="unknown", http_status=response.status_code, provider_error=error
                        )
                        atomic_json(log, record)
                        if (
                            response.status_code in (429, 500, 502, 503, 504)
                            and attempt < self.retries
                        ):
                            await asyncio.sleep(min(2**attempt, 8))
                            continue
                        raise provider_failure(record)
                    raw = response.json()
                    record.update(status="received_usage_unverified", response=raw)
                    atomic_json(log, record)
                    usage = decode_usage(raw)
                    # Persist the response BEFORE settlement: recovery can reconcile it.
                    record.update(status="received", response=raw, usage=asdict(usage))
                    atomic_json(log, record)
                    self.ledger.settle(request_id, usage)
                    record["status"] = "completed"
                    atomic_json(log, record)
                    text = "\n".join(
                        c["text"]
                        for item in raw.get("output", [])
                        for c in item.get("content", [])
                        if c.get("type") == "output_text"
                    )
                    calls = [
                        item
                        for item in raw.get("output", [])
                        if item.get("type") == "function_call"
                    ]
                    return ModelReply(text, usage, calls, raw)
                except (TimeoutError, httpx.TransportError):
                    self.ledger.unknown(request_id)
                    record["status"] = "unknown"
                    atomic_json(log, record)
                    if attempt == self.retries:
                        raise
                    await asyncio.sleep(min(2**attempt, 8))
                except BaseException:
                    self.ledger.unknown(request_id)
                    raise
        raise RuntimeError("Unreachable retry state")

    def recover(self, run_id: str) -> None:
        """Recover completed response spending; unsaved responses stay unknown."""
        for file in self.audit_dir.glob("*.json"):
            data = json.loads(file.read_text())
            if data.get("run_id") == run_id and "response" in data:
                try:
                    usage = decode_usage(data["response"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    self.ledger.unknown(data["request_id"])
                else:
                    self.ledger.settle(data["request_id"], usage)
                    data.update(status="completed", usage=asdict(usage))
                    atomic_json(file, data)
        self.ledger.recover_run(run_id)


class SummaryCache:
    """Opt-in cache; the caller records warm/cold and charged generation cost."""

    def __init__(self, path: Path):
        self.path = path
        path.mkdir(parents=True, exist_ok=True)

    def key(self, source_hash: str, model_config: dict[str, Any], prompt: str) -> str:
        return stable_hash(
            {"source": source_hash, "model": model_config, "prompt": prompt, "schema": 1}
        )

    def get(self, key: str) -> dict[str, Any] | None:
        file = self.path / f"{key}.json"
        return json.loads(file.read_text()) if file.exists() else None

    def put(self, key: str, text: str, usage: Usage) -> None:
        atomic_json(self.path / f"{key}.json", {"text": text, "usage": asdict(usage)})
