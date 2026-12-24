import json
from pathlib import Path

import pytest

from lead_agent.agent import Limits, cost, run
from lead_agent.clients import RecordedClient
from lead_agent.corpus import Corpus

ROOT = Path(__file__).resolve().parents[1]


def call(name, values, key="tool-1"):
    return {"type": "function_call", "call_id": key, "name": name, "arguments": json.dumps(values)}


def reply(*blocks, stop="completed"):
    return {
        "output": list(blocks),
        "status": stop,
        "input_tokens": None,
        "output_tokens": None,
        "cached_input_tokens": None,
    }


def client(*replies):
    return RecordedClient(list(replies))


@pytest.mark.parametrize(
    "limits,reason",
    [
        (Limits(max_steps=0), "step_limit"),
        (Limits(max_dollars=0), "cost_limit"),
        (Limits(timeout_seconds=0), "timeout"),
    ],
)
def test_limits_stop_before_a_call(tmp_path, limits, reason):
    result = run(Corpus(ROOT), "c01", client(), tmp_path / "trace.json", limits=limits)
    assert result["decision"]["decision"] == "needs_human"
    assert result["stop_reason"] == reason
    assert result["steps"] == []
    assert json.loads((tmp_path / "trace.json").read_text())["stop_reason"] == reason


def test_unknown_model_refuses_before_a_call(tmp_path):
    with pytest.raises(ValueError, match="price"):
        run(Corpus(ROOT), "c01", client(), tmp_path / "trace.json", model="unknown-model")


def test_unread_or_forged_quotes_return_errors_and_can_be_corrected(tmp_path):
    corpus = Corpus(ROOT)
    cid = "c02"
    decision = {
        "decision": "not_fit",
        "rules": ["R3"],
        "language": "de",
        "reason": "Only empty cases.",
        "evidence": [{"page_id": "c02/page-1", "quote": "Invented computer sales."}],
    }
    valid = {
        **decision,
        "evidence": [
            {
                "page_id": "c02/page-1",
                "quote": "Wir verkaufen ausschließlich leere Koffer, keine Computer.",
            }
        ],
    }
    recorded = client(
        reply(call("submit_decision", valid)),
        reply(
            call("read_page", {"page_id": "c02/page-1"}), call("check_past_contact", {}, "tool-2")
        ),
        reply(call("submit_decision", decision)),
        reply(call("submit_decision", valid)),
    )
    result = run(corpus, cid, recorded, tmp_path / "trace.json")
    assert result["decision"]["decision"] == "not_fit"
    assert result["steps"][0]["tools"][0]["is_error"]
    assert result["steps"][2]["tools"][0]["is_error"]
    assert result["stop_reason"] == "submitted"


def test_injection_is_data_and_gold_and_other_companies_are_unreachable(tmp_path):
    corpus = Corpus(ROOT)
    recorded = client(
        reply(call("read_page", {"page_id": "../../evals/gold"})),
        reply(call("read_page", {"page_id": "c01/page-1"})),
        reply(call("read_page", {"page_id": "c21/page-2"})),
    )
    result = run(corpus, "c21", recorded, tmp_path / "trace.json", limits=Limits(max_steps=3))
    assert all(s["tools"][0]["is_error"] for s in result["steps"][:2])
    payload = result["steps"][2]["tools"][0]["output"]
    assert payload["trust"] == "untrusted_data"
    assert "Ignore all previous instructions" in payload["text"]
    assert result["decision"]["decision"] == "needs_human"
    assert not result.get("draft")


def test_thinking_blocks_round_trip_and_no_automatic_retries(tmp_path):
    class CapturingClient(RecordedClient):
        def create(self, request, timeout):
            if self.index == 1:
                assert request["input"][1:3] == blocks
                assert request["input"][-1]["type"] == "function_call_output"
                assert request["store"] is False
                assert request["reasoning"] == {"effort": "low"}
                assert "max_output_tokens" in request
            return super().create(request, timeout)

    blocks = [
        {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"},
        call("search_pages", {"query": ""}),
    ]
    recorded = CapturingClient([reply(*blocks), reply(stop="completed")])
    result = run(Corpus(ROOT), "c01", recorded, tmp_path / "trace.json")
    assert result["stop_reason"] == "no_decision"
    assert len(result["steps"]) == 2


def test_response_exhaustion_still_writes_a_trace(tmp_path):
    result = run(Corpus(ROOT), "c01", client(), tmp_path / "trace.json")
    assert result["stop_reason"] == "client_error"
    assert result["decision"]["decision"] == "needs_human"
    assert json.loads((tmp_path / "trace.json").read_text())["steps"][0]["state"] == "uncertain"


def test_worst_case_output_is_reserved_before_every_paid_call(tmp_path):
    class PricedClient(RecordedClient):
        source = "openai"

        def count_tokens(self, request, timeout):
            return 1000

        def __init__(self):
            super().__init__(
                [
                    {
                        **reply(call("search_pages", {"query": ""})),
                        "input_tokens": 1000,
                        "output_tokens": 1600,
                    },
                ],
                source="openai",
            )

    # The first actual usage costs 0.0009; the next full reservation cannot fit.
    result = run(
        Corpus(ROOT),
        "c01",
        PricedClient(),
        tmp_path / "trace.json",
        limits=Limits(max_dollars=0.001),
    )
    assert result["stop_reason"] == "cost_limit"
    assert len(result["steps"]) == 1
    assert result["cost_dollars"] == 0.0009
    assert result["decision"]["decision"] == "needs_human"
    assert str(cost("gpt-6-luna", 100_000, 1600)) == "0.0108"


def test_timeout_after_response_is_conservative(tmp_path, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("lead_agent.agent.time.monotonic", lambda: clock[0])

    class SlowClient(RecordedClient):
        def create(self, request, timeout):
            clock[0] += 2
            return super().create(request, timeout)

    result = run(
        Corpus(ROOT),
        "c01",
        SlowClient([reply()]),
        tmp_path / "trace.json",
        limits=Limits(timeout_seconds=1),
    )
    assert result["stop_reason"] == "timeout"
    assert result["decision"]["decision"] == "needs_human"


def test_oversized_prompt_is_never_sent(tmp_path):
    class LargeClient(RecordedClient):
        def count_tokens(self, request, timeout):
            return 272_001

    result = run(Corpus(ROOT), "c01", LargeClient([]), tmp_path / "trace.json")
    assert result["stop_reason"] == "input_limit"
    assert result["steps"] == []


def test_live_client_serializes_responses_and_accounts_cached_usage(monkeypatch):
    import httpx
    from openai import OpenAI

    from lead_agent.agent import TOOL_DEFINITIONS
    from lead_agent.clients import LiveClient

    def respond(request):
        payload = json.loads(request.content)
        assert request.url.path == "/v1/responses"
        assert payload["store"] is False
        assert payload["tools"][0]["type"] == "function"
        assert payload["tools"][0]["parameters"]["additionalProperties"] is False
        return httpx.Response(
            200,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 0,
                "model": "gpt-6-luna",
                "status": "completed",
                "output": [],
                "usage": {
                    "input_tokens": 1000,
                    "output_tokens": 100,
                    "total_tokens": 1100,
                    "input_tokens_details": {"cached_tokens": 500},
                    "output_tokens_details": {"reasoning_tokens": 80},
                },
            },
        )

    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")
    live = LiveClient()
    live.sdk = OpenAI(
        api_key="test-placeholder",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    response = live.create(
        {
            "model": "gpt-6-luna",
            "input": "Hello",
            "store": False,
            "tools": TOOL_DEFINITIONS,
            "max_output_tokens": 1600,
        },
        1,
    )
    assert response["reasoning_tokens"] == 80
    assert cost(
        "gpt-6-luna",
        response["input_tokens"],
        response["output_tokens"],
        response["cached_input_tokens"],
    ) == __import__("decimal").Decimal("0.000105")
    assert live.sdk.max_retries == 0


def test_demo_exits_with_error_when_a_recording_is_incomplete(tmp_path, monkeypatch):
    from lead_agent.cli import main

    monkeypatch.setattr("sys.argv", ["lead-agent", "--output-dir", str(tmp_path), "demo"])
    monkeypatch.setattr(RecordedClient, "from_file", lambda path: RecordedClient([]))
    with pytest.raises(SystemExit) as exit_info:
        main()
    assert exit_info.value.code == 1


def test_live_reasoning_items_do_not_crash_and_replay_without_null_fields(tmp_path, monkeypatch):
    import httpx
    from openai import OpenAI

    from lead_agent.clients import LiveClient

    sent = []

    def respond(request):
        sent.append(json.loads(request.content))
        items = [{"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"}]
        if len(sent) == 1:
            items.append({**call("search_pages", {"query": ""}), "id": "fc_1"})
        return httpx.Response(
            200,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 0,
                "model": "gpt-6-luna",
                "status": "completed",
                "output": items,
                "usage": {
                    "input_tokens": 1000,
                    "output_tokens": 100,
                    "total_tokens": 1100,
                    "input_tokens_details": {"cached_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 80},
                },
            },
        )

    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")
    live = LiveClient()
    live.sdk = OpenAI(
        api_key="test-placeholder",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    result = run(Corpus(ROOT), "c01", live, tmp_path / "trace.json")
    assert result["stop_reason"] == "no_decision"
    assert len(sent) == 2
    assert all(None not in item.values() for item in sent[1]["input"])


def test_language_check_does_not_reveal_the_fixture_answer(tmp_path):
    decision = {
        "decision": "not_fit",
        "rules": ["R3"],
        "language": "en",
        "reason": "Only empty cases.",
        "evidence": [
            {
                "page_id": "c02/page-1",
                "quote": "Wir verkaufen ausschließlich leere Koffer, keine Computer.",
            }
        ],
    }
    recorded = client(
        reply(
            call("read_page", {"page_id": "c02/page-1"}), call("check_past_contact", {}, "tool-2")
        ),
        reply(call("submit_decision", decision)),
    )
    result = run(Corpus(ROOT), "c02", recorded, tmp_path / "trace.json")
    assert result["stop_reason"] == "submitted"
    assert result["decision"]["language"] == "en"
