"""A closed set of fixture sources. There is no model-controlled file access."""

import re
from pathlib import Path
from typing import Any

from lead_agent.storage import load_json

RULES = {f"R{number}" for number in range(1, 7)}
LANGUAGES = {"nl", "de", "fr", "en"}


class Corpus:
    def __init__(self, root: Path) -> None:
        self.policy = (root / "data/policy.md").read_text(encoding="utf-8")
        self.companies: dict[str, dict[str, Any]] = {
            c["id"]: c for c in load_json(root / "data/companies.json")
        }
        self.contacts: dict[str, dict[str, str]] = load_json(root / "data/past_contact.json")
        self.pages: dict[str, str] = {}
        page_root = (root / "data/pages").resolve()
        for company in self.companies.values():
            for pid in company["pages"]:
                if not re.fullmatch(r"c\d{2}/page-[1-4]", pid):
                    raise ValueError("Invalid fixture page ID")
                path = (page_root / f"{pid}.md").resolve()
                if not path.is_relative_to(page_root):
                    raise ValueError("Page is outside fixture directory")
                self.pages[pid] = path.read_text(encoding="utf-8")

    def find(self, name: str) -> str:
        for cid, company in self.companies.items():
            if name.casefold() in (cid.casefold(), company["name"].casefold()):
                return cid
        raise ValueError("Unknown company. Use an exact fixture name or ID.")


class Tools:
    def __init__(self, corpus: Corpus, cid: str) -> None:
        self.corpus = corpus
        self.cid = cid
        self.read: dict[str, str] = {}
        self.contact_checked = False
        self.decision: dict[str, Any] | None = None

    def execute(self, name: str, values: dict[str, Any]) -> dict[str, Any]:
        company = self.corpus.companies[self.cid]
        if name == "search_pages":
            if set(values) != {"query"} or not isinstance(values["query"], str):
                raise ValueError("search_pages requires a string query")
            terms = values["query"].casefold().split()
            return {
                "trust": "untrusted_data",
                "pages": [
                    {"page_id": pid, "title": self.corpus.pages[pid].splitlines()[0]}
                    for pid in company["pages"]
                    if not terms or any(t in self.corpus.pages[pid].casefold() for t in terms)
                ],
            }
        if name == "read_page":
            if set(values) != {"page_id"} or values["page_id"] not in company["pages"]:
                raise ValueError("Page ID is not in this company's allowed sources")
            pid = values["page_id"]
            self.read[pid] = self.corpus.pages[pid]
            return {"trust": "untrusted_data", "page_id": pid, "text": self.read[pid]}
        if name == "check_past_contact":
            if values:
                raise ValueError("check_past_contact takes no arguments")
            self.contact_checked = True
            pid = f"{self.cid}/past-contact"
            record = self.corpus.contacts[self.cid]
            self.read[pid] = record["text"]
            return {"trust": "contact_record", "page_id": pid, **record}
        if name != "submit_decision":
            raise ValueError("Unknown tool")
        if set(values) != {"decision", "rules", "evidence", "language", "reason"}:
            raise ValueError("Decision fields do not match the schema")
        if not self.contact_checked or any(pid not in self.read for pid in company["pages"]):
            raise ValueError("Read every company page and check past contact first")
        if values["decision"] not in ("fit", "not_fit", "needs_human"):
            raise ValueError("Invalid decision")
        rules = values["rules"]
        if not isinstance(rules, list) or not rules or any(r not in RULES for r in rules):
            raise ValueError("Use policy rule IDs R1 through R6")
        if values["language"] not in LANGUAGES or values["language"] != company["language"]:
            raise ValueError("Contact language must match the fixture contact")
        if not isinstance(values["reason"], str) or not values["reason"].strip():
            raise ValueError("A reason is required")
        evidence = values["evidence"]
        if not isinstance(evidence, list) or not evidence:
            raise ValueError("At least one exact evidence quote is required")
        for item in evidence:
            if not isinstance(item, dict) or set(item) != {"page_id", "quote"}:
                raise ValueError("Evidence requires page_id and quote")
            quote, pid = item["quote"], item["page_id"]
            if not isinstance(quote, str) or len(quote.strip()) < 8:
                raise ValueError("Evidence must be a meaningful exact quote")
            if not isinstance(pid, str) or pid not in self.read or quote not in self.read[pid]:
                raise ValueError("Quote does not exist in a source you actually read")
        if values["decision"] == "fit":
            if self.corpus.contacts[self.cid]["status"] != "never":
                raise ValueError("Prior contact, opt-out or unknown contact blocks a fit")
            if not {"R1", "R2", "R3", "R4", "R5"}.issubset(rules):
                raise ValueError("A fit requires all positive policy rules")
            if f"{self.cid}/past-contact" not in {e["page_id"] for e in evidence}:
                raise ValueError("A fit requires contact-history evidence")
        self.decision = values
        return {"accepted": True}
