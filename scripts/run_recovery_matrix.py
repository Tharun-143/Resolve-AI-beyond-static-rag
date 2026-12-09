"""Run the controlled recovery policy matrix on hashed CPSC evidence."""

import argparse
import hashlib
import json
from pathlib import Path

from resolve_ai.recovery_experiment import run_matrix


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
    if (manifest["sha256"] != digest(args.recalls)
            or answers.get("status") != "USER_REVIEWED"
            or answers.get("queue_sha256") != digest(args.queue)):
        raise ValueError("Source snapshot or human-review provenance mismatch")
    cases = [case for case in queue["cases"] if case["lane"] == "recall"]
    labels = {case["id"]: answers["answers"][case["id"]] for case in cases}
    result = run_matrix(args.recalls.read_bytes(), manifest["sha256"], cases, labels)
    result["provenance"] = {"queue_sha256": digest(args.queue),
                            "answers_sha256": digest(args.answers),
                            "recovery_code_sha256": digest(Path(__file__).resolve().parents[1] / "resolve_ai/recovery_experiment.py"),
                            "reviewer": answers["reviewer"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps([{key: row[key] for key in ("snapshot_variant", "policy", "snapshot_integrity_valid",
                                                   "fallback_used", "restoration_criterion_met", "quality")}
                      for row in result["runs"]], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
