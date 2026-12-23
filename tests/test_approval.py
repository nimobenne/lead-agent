import json
from pathlib import Path

import pytest

from lead_agent.agent import Limits, run
from lead_agent.approval import flags, review
from lead_agent.clients import RecordedClient
from lead_agent.corpus import Corpus

ROOT = Path(__file__).resolve().parents[1]


def fit_run(tmp_path):
    sample = RecordedClient.from_file(ROOT / "recordings/c01.json")
    return run(Corpus(ROOT), "c01", sample, tmp_path / "traces" / "trace.json")


def test_only_fit_gets_a_pending_draft(tmp_path):
    result = fit_run(tmp_path)
    draft = json.loads(Path(result["draft_path"]).read_text(encoding="utf-8"))
    assert result["decision"]["decision"] == "fit"
    assert draft["status"] == "pending" and draft["reviews"] == []
    assert draft["language"] == "nl" and draft["source"] == "scripted_sample"
    for cid in ("c02", "c03"):
        sample = RecordedClient.from_file(ROOT / f"recordings/{cid}.json")
        other = run(Corpus(ROOT), cid, sample, tmp_path / f"{cid}.json")
        assert "draft_path" not in other
        assert len(other["steps"]) == 3


def test_draft_call_cannot_bypass_run_limits(tmp_path):
    result = run(
        Corpus(ROOT),
        "c01",
        RecordedClient.from_file(ROOT / "recordings/c01.json"),
        tmp_path / "traces" / "trace.json",
        limits=Limits(max_steps=3),
    )
    assert result["decision"]["decision"] == "needs_human"
    assert result["stop_reason"] == "step_limit"
    assert "draft_path" not in result


def test_review_refuses_piped_approval(tmp_path, monkeypatch):
    result = fit_run(tmp_path)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(ValueError, match="interactive"):
        review(Path(result["draft_path"]).parent)
    assert json.loads(Path(result["draft_path"]).read_text())["status"] == "pending"


@pytest.mark.parametrize(
    "answers,status,choice,text",
    [
        (["a"], "approved", "approve", None),
        (["r"], "rejected", "reject", None),
        (["e", "Een aangepaste vraag.", "a"], "approved", "edit", "Een aangepaste vraag."),
        (["e", "Nog te beoordelen.", ""], "pending", "edit", "Nog te beoordelen."),
    ],
)
def test_review_saves_the_persons_choice(tmp_path, monkeypatch, answers, status, choice, text):
    result = fit_run(tmp_path)
    path = Path(result["draft_path"])
    original = json.loads(path.read_text(encoding="utf-8"))["text"]
    inputs = iter(answers)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
    review(path.parent)
    draft = json.loads(path.read_text(encoding="utf-8"))
    assert draft["status"] == status
    assert draft["text"] == (text or original)
    assert draft["reviews"][-1]["choice"] == choice
    assert draft["reviews"][-1]["final_text"] == draft["text"]
    assert draft["reviews"][-1]["time"]


def test_numbers_and_urls_must_exist_in_verified_evidence():
    evidence = [{"page_id": "a", "quote": "We offer 15 kits at https://example.com/kits."}]
    assert flags("15 kits: https://example.com/kits", evidence) == []
    flagged = flags("5 kits at https://example.com/other", evidence)
    assert any("5" in item for item in flagged)
    assert any("https://example.com/other" in item for item in flagged)
