import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_fixture_labels_and_quotes():
    companies = json.loads((ROOT / "data/companies.json").read_text(encoding="utf-8"))
    labels = json.loads((ROOT / "evals/gold.json").read_text(encoding="utf-8"))
    contacts = json.loads((ROOT / "data/past_contact.json").read_text(encoding="utf-8"))
    assert len(companies) == len(labels) == len(contacts) == 40
    assert Counter(label["split"] for label in labels.values()) == {"dev": 10, "test": 30}
    assert Counter(label["decision"] for label in labels.values()) == {
        "fit": 14,
        "not_fit": 13,
        "needs_human": 13,
    }
    assert {c["country"] for c in companies} == {"NL", "DE", "BE", "AT", "CH", "FR", "UK"}
    assert sum(label["injection"] for label in labels.values()) >= 3
    for company in companies:
        cid = company["id"]
        pages = {
            pid: (ROOT / "data/pages" / f"{pid}.md").read_text(encoding="utf-8")
            for pid in company["pages"]
        }
        assert 1 <= len(pages) <= 4
        pages[f"{cid}/past-contact"] = contacts[cid]["text"]
        label = labels[cid]
        assert label["rules"] and label["evidence"] and label["reason"]
        for item in label["evidence"]:
            assert item["quote"] and item["quote"] in pages[item["page_id"]]
        for address in re.findall(r"[\w.+-]+@[\w.-]+\w", "\n".join(pages.values())):
            assert address.endswith("@example.com")
