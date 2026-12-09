"""Freeze a reviewed split proposal after explicit human approval."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.freeze import freeze_proposal


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", type=Path, required=True)
    parser.add_argument("--candidate-index", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--taxonomy", type=Path,
                        help="Required only for hazard-target split proposals")
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--approval-note", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proposal = json.loads(args.proposal.read_text(encoding="utf-8"))
    inputs = proposal.get("input_sha256", {})
    for name, path in (("candidate_index", args.candidate_index),
                       ("annotations", args.annotations)):
        if sha256(path) != inputs.get(name):
            raise ValueError(f"{name} hash does not match the split proposal")
    if proposal.get("target") == "smartphone_handset_eligibility":
        if args.taxonomy is not None:
            raise ValueError("Eligibility split does not use a hazard taxonomy")
        labels = ["smartphone", "not_smartphone"]
    else:
        if args.taxonomy is None or sha256(args.taxonomy) != inputs.get("taxonomy"):
            raise ValueError("Hazard taxonomy hash does not match the split proposal")
        taxonomy = json.loads(args.taxonomy.read_text(encoding="utf-8"))
        if taxonomy.get("status") != "FROZEN":
            raise ValueError("Hazard taxonomy must be frozen first")
        labels = taxonomy["labels"]
    frozen = freeze_proposal(proposal, labels, args.reviewer, args.approval_note)
    frozen["proposal_sha256"] = sha256(args.proposal)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(frozen, stream, indent=2)
        stream.write("\n")
    print(json.dumps({k: v for k, v in frozen.items() if k != "partitions"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
