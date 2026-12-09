"""Bounded, immutable acquisition of approved official public data."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

ALLOWED_HOSTS = {"www.saferproducts.gov", "www.cpsc.gov", "opendata.fcc.gov"}
USER_AGENT = "RESOLVE-AI-research-audit/0.1 (official public data; contact: local student project)"


class SourceError(RuntimeError):
    pass


class OfficialRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_official_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def require_official_https(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise SourceError(f"Unapproved source URL: {url}")


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


def fetch_snapshot(
    url: str,
    output_dir: Path,
    filename: str,
    *,
    max_bytes: int,
    timeout: int = 60,
    attempts: int = 3,
) -> dict:
    """Fetch one official URL with a byte cap and write a manifest even on failure."""
    require_official_https(url)
    output_dir.mkdir(parents=True, exist_ok=False)
    if Path(filename).name != filename:
        raise ValueError("filename must be a basename")
    manifest = {
        "url": url,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "FAILED",
        "attempts": [],
        "filename": filename,
    }
    opener = build_opener(OfficialRedirects())
    for attempt in range(1, attempts + 1):
        partial = output_dir / (filename + ".partial")
        digest = hashlib.sha256()
        size = 0
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
            with opener.open(req, timeout=timeout) as response, partial.open("xb") as sink:
                status = response.status
                content_type = response.headers.get("Content-Type", "")
                content_length = response.headers.get("Content-Length")
                if content_length and int(content_length) > max_bytes:
                    raise SourceError(f"Content-Length {content_length} exceeds cap {max_bytes}")
                while True:
                    chunk = response.read(min(1024 * 1024, max_bytes - size + 1))
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_bytes:
                        raise SourceError(f"Response exceeded cap {max_bytes}")
                    digest.update(chunk)
                    sink.write(chunk)
            final = output_dir / filename
            os.replace(partial, final)
            manifest.update({
                "status": "DOWNLOADED",
                "http_status": status,
                "content_type": content_type,
                "byte_count": size,
                "sha256": digest.hexdigest(),
                "final_url": response.geturl(),
            })
            manifest["attempts"].append({"attempt": attempt, "status": status})
            break
        except (HTTPError, URLError, TimeoutError, OSError, SourceError) as exc:
            partial.unlink(missing_ok=True)
            code = exc.code if isinstance(exc, HTTPError) else None
            manifest["attempts"].append({"attempt": attempt, "http_status": code, "error": str(exc)})
            if isinstance(exc, SourceError) or (code is not None and code < 500 and code != 429):
                break
            if attempt < attempts:
                time.sleep(min(2 ** (attempt - 1), 4))
    write_json(output_dir / "manifest.json", manifest)
    return manifest


def new_snapshot_dir(root: Path, source: str) -> Path:
    base = root / "data" / "raw" / source
    stamp = utc_stamp()
    for i in range(100):
        path = base / (stamp if i == 0 else f"{stamp}-{i:02d}")
        if not path.exists():
            return path
    raise SourceError("Could not allocate a unique snapshot directory")
