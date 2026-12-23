"""Anthropic Messages and explicitly scripted offline responses."""

import os
from pathlib import Path
from typing import Any, Protocol

from lead_agent.storage import load_json


class Client(Protocol):
    source: str

    def count_tokens(self, request: dict[str, Any], timeout: float) -> int: ...

    def create(self, request: dict[str, Any], timeout: float) -> dict[str, Any]: ...


class LiveClient:
    source = "anthropic"

    def __init__(self) -> None:
        from anthropic import Anthropic

        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ValueError("ANTHROPIC_API_KEY is required for live calls")
        # No automatic generation retry: a lost response may still be billed.
        self.sdk = Anthropic(max_retries=0)

    def count_tokens(self, request: dict[str, Any], timeout: float) -> int:
        counted = self.sdk.with_options(timeout=timeout).messages.count_tokens(
            **{key: value for key, value in request.items() if key != "max_tokens"}
        )
        return int(counted.input_tokens)

    def create(self, request: dict[str, Any], timeout: float) -> dict[str, Any]:
        message = self.sdk.with_options(timeout=timeout).messages.create(**request)
        return {
            "content": [b.model_dump(mode="json") for b in message.content],
            "stop_reason": message.stop_reason,
            "input_tokens": message.usage.input_tokens,
            "output_tokens": message.usage.output_tokens,
        }


class RecordedClient:
    source = "scripted_sample"

    def __init__(self, replies: list[dict[str, Any]], source: str = "scripted_sample") -> None:
        self.replies = replies
        self.index = 0
        self.source = source

    @classmethod
    def from_file(cls, path: Path) -> "RecordedClient":
        data = load_json(path)
        if data["source"] not in ("scripted_sample", "recorded_model_output"):
            raise ValueError("Unknown recording provenance")
        return cls(data["replies"], data["source"])

    def count_tokens(self, request: dict[str, Any], timeout: float) -> int:
        # Only a deterministic reservation for offline limit tests, not measured usage.
        return 1000

    def create(self, request: dict[str, Any], timeout: float) -> dict[str, Any]:
        if self.index >= len(self.replies):
            raise ValueError("Recording exhausted")
        reply = self.replies[self.index]
        self.index += 1
        return reply
