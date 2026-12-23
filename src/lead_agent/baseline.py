"""Sentence keyword rules from the policy and ten dev companies only.

No gold access, company-specific rules, semantic negation or contradiction solver.
Freeze these rules before reading the held-out pages or measuring their scores.
"""

import re
from typing import Any

from lead_agent.corpus import Corpus

TERRITORY = (
    r"Nederland|Deutschland|Belgium|Belgique|Belgien|France|Österreich|UK|"
    r"Switzerland|Netherlands|Germany|Austria|Suisse|Schweiz|United Kingdom"
)
SERVICE = r"deliver|supply|serve|livr|liefer|lever"
CHANNEL = r"reseller|integrator|wederverkoper|wiederverkäufer|revendeur"
HARDWARE = r"hardware|computer|laptop|tablet|fabricants tiers|anderer hersteller"
BUSINESS = r"business|zakelijk|unternehmen|geschäftskunden|entreprises"
PRODUCT = r"(?:rugged|robuust|robust|durci).*?(?:laptop|tablet|computerkits?)"
EMAIL = r"[\w.+-]+@example\.com\b"
LANGUAGE = r"English|Nederlands|Deutsch|français"
EXCLUSIONS = {
    "R1": r"(?:only|exclusively) (?:sell|serve|supply).*outside (?:Europe|the EU)",
    "R2": (
        r"permanently (?:ceased trading|closed)|rental.only|repair.only|software.only|"
        r"consumer.only|own.products.only|only (?:rent|repair)|"
        r"only (?:our own|software|consumer) (?:products|devices|customers)"
    ),
    "R3": (
        r"ausschließlich leere Koffer, keine Computer|"
        r"only (?:empty cases|bags|clothing|separate components|fixed office desktops)"
    ),
}


def matches(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.I) is not None


def decide(corpus: Corpus, cid: str) -> dict[str, Any]:
    company = corpus.companies[cid]
    sentences = [
        {"page_id": pid, "quote": sentence.strip()}
        for pid in company["pages"]
        for line in corpus.pages[pid].splitlines()
        if line.strip() and not line.startswith("#")
        for sentence in re.split(r"(?<=[.!?])\s+", line)
        if sentence.strip()
    ]
    full_text = " ".join(item["quote"] for item in sentences)
    contact = corpus.contacts[cid]
    history = {"page_id": f"{cid}/past-contact", "quote": contact["text"]}

    def result(
        decision: str, rules: list[str], evidence: list[dict[str, str]], reason: str
    ) -> dict[str, Any]:
        return {
            "decision": decision,
            "rules": rules,
            "evidence": evidence,
            "language": company["language"],
            "reason": reason,
        }

    for rule, pattern in EXCLUSIONS.items():
        for item in sentences:
            if matches(pattern, item["quote"]):
                return result("not_fit", [rule], [item], f"Exclusion keyword for {rule}.")
    if contact["status"] in ("contacted", "opt_out"):
        return result("not_fit", ["R5"], [history], "Earlier contact or opt-out.")
    positives: dict[str, dict[str, str]] = {}
    for item in sentences:
        text = item["quote"]
        if matches(TERRITORY, text) and matches(SERVICE, text):
            positives.setdefault("R1", item)
        if matches(CHANNEL, text) and matches(HARDWARE, text) and matches(BUSINESS, full_text):
            positives.setdefault("R2", item)
        if matches(PRODUCT, text):
            positives.setdefault("R3", item)
        if matches(EMAIL, text) and matches(LANGUAGE, full_text):
            positives.setdefault("R4", item)
    if contact["status"] == "never":
        positives["R5"] = history
    missing = sorted({f"R{i}" for i in range(1, 6)} - positives.keys())
    evidence = list({(e["page_id"], e["quote"]): e for e in positives.values()}.values())
    if missing:
        return result(
            "needs_human",
            [*missing, "R6"],
            evidence or sentences[:1],
            "No positive keyword evidence for " + ", ".join(missing) + ".",
        )
    return result("fit", sorted(positives), evidence, "All positive keyword checks matched.")
