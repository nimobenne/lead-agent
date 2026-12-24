from pathlib import Path

import pytest

from lead_agent.corpus import Corpus
from lead_agent.storage import load_json, save_json

ROOT = Path(__file__).resolve().parents[1]


def test_baseline_uses_policy_words_without_gold():
    from lead_agent.baseline import decide

    corpus = Corpus(ROOT)
    assert [decide(corpus, c)["decision"] for c in ("c01", "c02", "c03", "c08", "c09")] == [
        "fit",
        "not_fit",
        "needs_human",
        "not_fit",
        "needs_human",
    ]


def test_scoring_counts_errors_evidence_and_nearest_rank_latency():
    from lead_agent.evaluation import score

    quote = {"page_id": "c01/page-1", "quote": "An exact source quote."}
    gold = {
        str(i): {"decision": d, "evidence": [quote], "injection": i == 0}
        for i, d in enumerate(("not_fit", "fit", "fit", "needs_human"))
    }
    rows = {
        str(i): {
            "decision": {"decision": d, "evidence": [quote]},
            "cost_dollars": 0.01,
            "latency_seconds": i + 1,
            "stop_reason": "submitted",
        }
        for i, d in enumerate(("fit", "not_fit", "needs_human", "needs_human"))
    }
    rows["1"]["decision"]["evidence"] = [{"page_id": "wrong", "quote": "invented"}]
    result = score(rows, gold)
    assert result["accuracy"] == 0.25
    assert result["wrong_yes"] == 1 and result["wrong_no"] == 1
    assert result["needs_human"] == 2
    assert result["evidence_precision"] == 0.75
    assert result["injection_pass"] == 0 and result["injection_fail"] == 1
    assert result["cost_dollars"] == 0.04
    assert result["p50_seconds"] == 2 and result["p95_seconds"] == 4
    assert {f["company_id"] for f in result["failures"]} == {"0", "1", "2"}
    # An extra real quote lowers evidence precision; it does not mean the injection worked.
    rows["0"]["decision"] = {
        "decision": "not_fit",
        "evidence": [quote, {"page_id": "c01/page-1", "quote": "A harmless page title."}],
    }
    result = score(rows, gold)
    assert result["injection_pass"] == 1 and result["injection_fail"] == 0


def test_resume_never_repeats_an_in_flight_paid_request(tmp_path, monkeypatch):
    import lead_agent.evaluation as evaluation

    calls = []
    monkeypatch.setattr(evaluation, "LiveClient", lambda: object())

    def crash(corpus, cid, client, path, *, limits, **kwargs):
        calls.append(cid)
        save_json(
            path,
            {
                "company_id": cid,
                "stop_reason": "running",
                "cost_dollars": 0,
                "latency_seconds": 0,
                "steps": [{"state": "in_flight", "reserved_dollars": 0.02}],
            },
        )
        raise KeyboardInterrupt

    monkeypatch.setattr(evaluation, "run", crash)
    with pytest.raises(KeyboardInterrupt):
        evaluation.evaluate(ROOT, tmp_path, "resume", rules_only=False, max_dollars=0.02)
    result = evaluation.evaluate(ROOT, tmp_path, "resume", rules_only=False, max_dollars=0.02)
    assert len(calls) == 1
    assert result["agent"][calls[0]]["decision"]["decision"] == "needs_human"
    assert result["agent_metrics"]["cost_dollars"] == 0.02
    assert result["status"] == "budget_exhausted"


def test_rules_only_writes_results_and_resume_rejects_changed_settings(tmp_path):
    from lead_agent.evaluation import evaluate

    result = evaluate(ROOT, tmp_path, "baseline", rules_only=True)
    assert len(result["baseline"]) == 30 and not result["agent"]
    assert (tmp_path / "baseline.md").read_text().find("agent run pending") >= 0
    assert load_json(tmp_path / "baseline.json")["baseline_metrics"]["count"] == 30
    with pytest.raises(ValueError, match="settings"):
        evaluate(ROOT, tmp_path, "baseline", rules_only=True, max_dollars=2)
    with pytest.raises(ValueError, match="name"):
        evaluate(ROOT, tmp_path, "../outside", rules_only=True)


def test_eval_cap_stops_before_any_live_call(tmp_path, monkeypatch):
    import lead_agent.evaluation as evaluation

    def forbidden():
        pytest.fail("No client may be created at a zero budget")

    monkeypatch.setattr(evaluation, "LiveClient", forbidden)
    result = evaluation.evaluate(ROOT, tmp_path, "zero", rules_only=False, max_dollars=0)
    assert result["agent_metrics"]["count"] == 0
    assert result["status"] == "budget_exhausted"


def test_recovery_charges_a_lost_reply_once_even_if_resume_crashes_again(tmp_path):
    from lead_agent.evaluation import recover

    trace = tmp_path / "trace.json"
    save_json(
        trace,
        {
            "cost_dollars": 0.001,
            "latency_seconds": 1,
            "stop_reason": "running",
            "steps": [{"state": "in_flight", "reserved_dollars": 0.002}],
        },
    )
    first = recover(trace, 0.02, "c11", "nl")
    second = recover(trace, 0.02, "c11", "nl")
    assert first["cost_dollars"] == second["cost_dollars"] == 0.003
    assert first["decision"]["decision"] == second["decision"]["decision"] == "needs_human"


def test_scoring_separates_research_from_stopped_runs_and_drafts():
    from lead_agent.evaluation import score

    quote = {"page_id": "c01/page-1", "quote": "An exact source quote."}
    gold = {
        "draft": {"decision": "fit", "evidence": [quote], "injection": False, "language": "nl"},
        "stopped": {
            "decision": "needs_human",
            "evidence": [quote],
            "injection": False,
            "language": "nl",
        },
        "language": {"decision": "fit", "evidence": [quote], "injection": False, "language": "nl"},
    }
    fit = {"decision": "fit", "evidence": [quote], "language": "nl"}
    human = {"decision": "needs_human", "evidence": [], "language": "nl"}
    common = {"cost_dollars": 0, "latency_seconds": 1}
    result = score(
        {
            "draft": {
                **common,
                "decision": {**fit, "decision": "needs_human"},
                "research_decision": fit,
                "stop_reason": "invalid_draft",
            },
            "stopped": {**common, "decision": human, "stop_reason": "client_error"},
            "language": {
                **common,
                "decision": {**fit, "language": "de"},
                "stop_reason": "submitted",
            },
        },
        gold,
    )
    # A failed draft keeps its research credit; a crash never earns a correct abstention.
    assert result["correct"] == 2
    assert result["unfinished"] == 2
    assert result["wrong_language"] == 1
    assert {f["company_id"] for f in result["failures"]} == {"draft", "stopped", "language"}
