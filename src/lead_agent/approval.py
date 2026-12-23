"""Pending drafts and interactive review. No send capability exists."""

import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from lead_agent.storage import load_json, save_json

NUMBERS = re.compile(r"\d+(?:[.,]\d+)*%?")
URLS = re.compile(r"https?://[^\s<>()]+|(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>()]*)?", re.I)


def flags(text: str, evidence: list[dict[str, str]]) -> list[str]:
    verified = "\n".join(item["quote"] for item in evidence)
    warnings = []
    for pattern, label in ((NUMBERS, "Number"), (URLS, "URL")):
        known = {match.rstrip(".,;:!?\"'") for match in pattern.findall(verified)}
        for match in sorted(set(pattern.findall(text))):
            token = match.rstrip(".,;:!?\"'")
            if token not in known:
                warnings.append(f"{label} absent from verified evidence: {token}")
    return warnings


def save_pending(
    path: Path, text: str, company: str, decision: dict[str, Any], source: str
) -> None:
    if decision["decision"] != "fit":
        raise ValueError("Only a fit may receive a pending draft")
    save_json(
        path,
        {
            "company": company,
            "language": decision["language"],
            "source": source,
            "text": text,
            "evidence": decision["evidence"],
            "status": "pending",
            "flags": flags(text, decision["evidence"]),
            "reviews": [],
            "created_at": datetime.now(UTC).isoformat(),
        },
    )


def review(directory: Path) -> int:
    if not sys.stdin.isatty():
        raise ValueError("Review requires an interactive terminal; piped approval is refused")
    count = 0
    for path in sorted(directory.glob("*.json")):
        draft = load_json(path)
        if draft["status"] != "pending":
            continue
        print(f"\n{draft['company']} ({draft['language']}, {draft['source']})\n{draft['text']}")
        for item in draft["evidence"]:
            print(f"  Evidence [{item['page_id']}]: {item['quote']}")
        for warning in flags(draft["text"], draft["evidence"]):
            print(f"  REVIEW FLAG: {warning}")
        try:
            choice = input("[a]pprove / [e]dit / [r]eject / [s]kip: ").strip().lower()
            if choice not in ("a", "e", "r"):
                continue
            text, status = draft["text"], "pending"
            if choice == "e":
                text = input("Final message (one line): ").strip()
                if not text:
                    print("Empty edit; draft kept pending without changes.")
                    continue
                for warning in flags(text, draft["evidence"]):
                    print(f"  REVIEW FLAG: {warning}")
                if input("[a]pprove edited text / Enter to keep pending: ").strip().lower() == "a":
                    status = "approved"
            elif choice == "a":
                status = "approved"
            else:
                status = "rejected"
        except (EOFError, KeyboardInterrupt):
            print("\nReview stopped. Current draft kept pending.")
            break
        # No CLI flag, API route or model tool reaches this write without terminal input.
        draft.update(text=text, status=status, flags=flags(text, draft["evidence"]))
        draft["reviews"].append(
            {
                "choice": {"a": "approve", "e": "edit", "r": "reject"}[choice],
                "final_text": text,
                "status": status,
                "time": datetime.now(UTC).isoformat(),
            }
        )
        save_json(path, draft)
        count += 1
        print(f"Saved {status}. Nothing was sent.")
    print(f"Reviewed {count} draft(s).")
    return count
