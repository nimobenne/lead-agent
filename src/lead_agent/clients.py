"""OpenAI Responses and explicitly scripted offline responses."""

import json
import os
from pathlib import Path
from typing import Any, Protocol

from lead_agent.storage import load_json


def input_bound(request: dict[str, Any]) -> int:
    # One token per UTF-8 byte, plus framing/schema overhead. The session also
    # reserves prior output tokens for reasoning represented by opaque ciphertext.
    return len(json.dumps(request, ensure_ascii=True).encode("utf-8")) + 4096


class Client(Protocol):
    source: str

    def count_tokens(self, request: dict[str, Any], timeout: float) -> int: ...

    def create(self, request: dict[str, Any], timeout: float) -> dict[str, Any]: ...


class LiveClient:
    source = "openai"

    def __init__(self) -> None:
        from openai import OpenAI

        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY is required for live calls")
        # No automatic generation retry: a lost response may still be billed.
        self.sdk = OpenAI(max_retries=0)

    def count_tokens(self, request: dict[str, Any], timeout: float) -> int:
        return input_bound(request)

    def create(self, request: dict[str, Any], timeout: float) -> dict[str, Any]:
        message = self.sdk.with_options(timeout=timeout).responses.create(**request)
        if message.usage is None:
            raise ValueError("Response has no billable usage; reserve the full request")
        return {
            "id": message.id,
            # Items are sent back as input, so keep only the fields the API returned.
            "output": [b.model_dump(mode="json", exclude_unset=True) for b in message.output],
            "status": message.status,
            "incomplete_details": (
                message.incomplete_details.model_dump() if message.incomplete_details else None
            ),
            "input_tokens": message.usage.input_tokens,
            "cached_input_tokens": message.usage.input_tokens_details.cached_tokens,
            "output_tokens": message.usage.output_tokens,
            "reasoning_tokens": message.usage.output_tokens_details.reasoning_tokens,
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
        return input_bound(request)

    def create(self, request: dict[str, Any], timeout: float) -> dict[str, Any]:
        if self.index >= len(self.replies):
            raise ValueError("Recording exhausted")
        reply = self.replies[self.index]
        self.index += 1
        return reply
