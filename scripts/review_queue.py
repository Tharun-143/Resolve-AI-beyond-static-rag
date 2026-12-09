"""Inspect a CPSC review queue and record human decisions separately."""

import argparse
import json
from pathlib import Path

from resolve_ai.review import append_decision, export_review, latest_decisions, progress


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True, help="Append-only JSONL decision log")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    show = sub.add_parser("show")
    show.add_argument("--report-id")
    record = sub.add_parser("record")
    record.add_argument("--report-id", required=True)
    record.add_argument("--eligible", choices=["yes", "no", "uncertain"], required=True)
    record.add_argument("--reason", default="")
    record.add_argument("--reviewer", required=True)
    record.add_argument("--hazard", default="")
    record.add_argument("--final", action="store_true")
    export = sub.add_parser("export")
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--require-final", action="store_true")
    args = parser.parse_args()
    if args.command == "status":
        result = progress(args.queue, args.log)
    elif args.command == "show":
        rows, latest = latest_decisions(args.queue, args.log)
        source = next((r for r in rows if r["report_id"] == args.report_id), None) if args.report_id else next(
            (r for r in rows if r["report_id"] not in latest), None)
        result = {"record": source, "current_decision": latest.get(source["report_id"]) if source else None,
                  "note": "Queue excerpts are navigation aids. Inspect the official record before a final decision."}
    elif args.command == "record":
        result = append_decision(args.queue, args.log, args.report_id, {
            "human_eligible": args.eligible, "exclusion_reason": args.reason,
            "reviewer": args.reviewer, "hazard_label": args.hazard,
            "adjudication_status": "final" if args.final else "",
        })
    else:
        result = export_review(args.queue, args.log, args.output, args.require_final)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
