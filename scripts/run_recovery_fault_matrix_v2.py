"""Save a hash-linked four-fault, three-policy recovery comparison."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.recovery_fault_matrix_v2 import run_fault_matrix

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalls", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--queue", required=True, type=Path)
    parser.add_argument("--answers", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    if (digest(args.recalls) != manifest["sha256"]
            or answers.get("status") != "USER_REVIEWED"
            or answers.get("queue_sha256") != digest(args.queue)):
        raise ValueError("Source or review provenance mismatch")
    cases = [case for case in queue["cases"] if case["lane"] == "recall"]
    labels = {case["id"]: answers["answers"][case["id"]] for case in cases}
    result = run_fault_matrix(args.recalls.read_bytes(), manifest["sha256"], cases, labels)
    result["provenance"] = {"queue_sha256": digest(args.queue),
                            "answers_sha256": digest(args.answers),
                            "code_sha256": digest(ROOT / "resolve_ai/recovery_fault_matrix_v2.py")}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps([{"fault": row["fault"], "policy": row["policy"],
                       "used": row["fallback_used"], "restored": row["restoration_criterion_met"],
                       "error": row["error"]} for row in result["runs"]], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
