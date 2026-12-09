"""Save a fixed official CPSC mobile-device battery guidance page with hashes."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


URL = ("https://www.cpsc.gov/Newsroom/News-Releases/2013/"
       "CPSC-CTIA-Remind-Consumers-to-Shop-Safely-When-Choosing-Replacement-Mobile-Device-Batteries")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    request = Request(URL, headers={"User-Agent": "RESOLVE-AI-academic-research/1.0"})
    with urlopen(request, timeout=45) as response:
        content = response.read(5_000_001)
        if len(content) > 5_000_000 or response.status != 200:
            raise ValueError("Unexpected response size or status")
        content_type = response.headers.get("Content-Type", "")
        final_url = response.url
    if "html" not in content_type.lower() or not final_url.startswith("https://www.cpsc.gov/"):
        raise ValueError("Unexpected source host or content type")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / "guidance.html").write_bytes(content)
    manifest = {"publisher": "U.S. Consumer Product Safety Commission",
                "url": URL, "final_url": final_url,
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "content_type": content_type, "byte_count": len(content),
                "sha256": hashlib.sha256(content).hexdigest()}
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
