"""Save fixed official smartphone support programmes with source hashes."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse


SOURCES = {
    "pixel_7a": ("Google", "https://support.google.com/pixelphone/answer/16043453?hl=en"),
    "pixel_6a": ("Google", "https://support.google.com/pixelphone/answer/16340779?hl=en"),
    "pixel_4a": ("Google", "https://support.google.com/pixelphone/answer/15701861?hl=en"),
    "iphone_14_plus": ("Apple", "https://support.apple.com/en-us/iphone-14-plus-service-program-for-rear-camera-issue"),
}
ALLOWED_HOSTS = {"support.google.com", "support.apple.com"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--source", nargs="+", choices=SOURCES, required=True)
    args = parser.parse_args()
    if len(set(args.source)) != len(args.source):
        raise ValueError("Duplicate source")
    results = []
    for key in args.source:
        publisher, url = SOURCES[key]
        request = Request(url, headers={"User-Agent": "Mozilla/5.0 RESOLVE-AI-academic-research",
                                        "Accept": "text/html"})
        with urlopen(request, timeout=45) as response:
            body = response.read(5_000_001)
            status = response.status
            content_type = response.headers.get("Content-Type", "")
            final_url = response.url
        if (status != 200 or len(body) > 5_000_000 or "html" not in content_type.lower()
                or urlparse(final_url).hostname not in ALLOWED_HOSTS):
            raise ValueError(f"Unexpected response for {key}")
        folder = args.output_dir / key
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "source.html").write_bytes(body)
        manifest = {"source_id": key, "publisher": publisher, "source_type": "MANUFACTURER_SERVICE_PROGRAM",
                    "url": url, "final_url": final_url, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                    "http_status": status, "content_type": content_type,
                    "byte_count": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        results.append({"source_id": key, "byte_count": len(body), "sha256": manifest["sha256"]})
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
