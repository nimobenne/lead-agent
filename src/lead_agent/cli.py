"""Command-line entry point. All fixture paths are relative to the repository root."""

import argparse
import uuid
from pathlib import Path

from lead_agent.agent import Limits, run
from lead_agent.approval import review
from lead_agent.clients import LiveClient, RecordedClient
from lead_agent.corpus import Corpus
from lead_agent.storage import save_json

DEMO_IDS = ("c01", "c02", "c03")


def main() -> int:
    parser = argparse.ArgumentParser(prog="lead-agent")
    parser.add_argument("--output-dir", type=Path, default=Path("runs"))
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "record"):
        sub = commands.add_parser(command)
        sub.add_argument("company")
        sub.add_argument("--max-steps", type=int, default=10)
        sub.add_argument("--max-dollars", type=float, default=0.02)
        sub.add_argument("--timeout", type=float, default=60)
    commands.add_parser("demo")
    commands.add_parser("review")
    args = parser.parse_args()
    try:
        if args.command == "review":
            review(args.output_dir / "drafts")
            return 0
        corpus = Corpus(Path.cwd())
        if args.command == "demo":
            for cid in DEMO_IDS:
                sample = RecordedClient.from_file(Path("recordings") / f"{cid}.json")
                path = args.output_dir / "traces" / f"{cid}-{uuid.uuid4().hex}.json"
                result = run(corpus, cid, sample, path)
                print(
                    f"{cid} {result['company']}: {result['decision']['decision']} "
                    f"({result['source']}, ${result['cost_dollars']:.6f})"
                )
                if "draft_path" in result:
                    print(f"Pending draft: {result['draft_path']}")
            return 0
        cid = corpus.find(args.company)
        if args.command == "record" and cid not in DEMO_IDS:
            raise ValueError("Only the three dev demo companies can replace demo recordings")
        live = LiveClient()
        path = args.output_dir / "traces" / f"{cid}-{uuid.uuid4().hex}.json"
        result = run(
            corpus,
            cid,
            live,
            path,
            limits=Limits(
                max_steps=args.max_steps, max_dollars=args.max_dollars, timeout_seconds=args.timeout
            ),
        )
        print(f"{result['company']}: {result['decision']['decision']} ({result['stop_reason']})")
        print(f"Trace: {path}")
        if "draft_path" in result:
            print(f"Pending draft: {result['draft_path']}. Use review before any approval.")
        if args.command == "record":
            if result["stop_reason"] != "submitted":
                raise ValueError("Incomplete run; kept the existing recording")
            save_json(
                Path("recordings") / f"{cid}.json",
                {
                    "source": "recorded_model_output",
                    "company_id": cid,
                    "recorded_at": result["started_at"],
                    "model": result["model"],
                    "replies": [step["response"] for step in result["steps"]],
                },
            )
        return 0
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
