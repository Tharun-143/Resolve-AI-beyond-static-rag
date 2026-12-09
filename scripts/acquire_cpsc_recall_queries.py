"""Save and hash bounded official CPSC recall API product-name searches."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ALLOWED_TERMS = ("cell", "mobile", "galaxy", "iphone", "pixel")
BASE_URL = "https://www.saferproducts.gov/RestWebServices/Recall"


def fetch_term(term: str, output_dir: Path) -> dict:
    url = BASE_URL + "?" + urlencode({"format": "json", "ProductName": term})
    request = Request(url, headers={"User-Agent": "RESOLVE-AI-academic-research/1.0",
                                    "Accept": "application/json"})
    with urlopen(request, timeout=45) as response:
        body = response.read(20_000_001)
        if len(body) > 20_000_000:
            raise ValueError("Response exceeds 20 MB safety bound")
        status = response.status
        content_type = response.headers.get("Content-Type", "")
    if status != 200 or "json" not in content_type.lower():
        raise ValueError(f"Unexpected response: HTTP {status}, {content_type}")
    records = json.loads(body)
    if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
        raise ValueError("Expected list of recall records")
    if any("RecallNumber" not in row or "URL" not in row for row in records):
        raise ValueError("Missing recall identity fields")
    output_dir.mkdir(parents=True, exist_ok=False)
    payload = output_dir / "recalls.json"
    payload.write_bytes(body)
    manifest = {"status": "DOWNLOADED", "publisher": "U.S. Consumer Product Safety Commission",
                "url": url, "term": term, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "http_status": status, "content_type": content_type,
                "byte_count": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                "record_count": len(records)}
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--term", choices=ALLOWED_TERMS)
    selection.add_argument("--terms", nargs="+", choices=ALLOWED_TERMS)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.term:
        print(json.dumps(fetch_term(args.term, args.output_dir), indent=2))
    else:
        if len(set(args.terms)) != len(args.terms):
            raise ValueError("Duplicate query term")
        results = [fetch_term(term, args.output_dir / term) for term in args.terms]
        print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
