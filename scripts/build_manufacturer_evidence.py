"""Extract versioned source-field chunks from saved official service pages."""

import argparse
import hashlib
import json
from pathlib import Path

from lxml import html


SOURCE_METADATA = {
    "pixel_7a": {"model": "Pixel 7a", "published_at": "2025-04-23"},
    "pixel_6a": {"model": "Pixel 6a", "published_at": "2025-07-02"},
    "pixel_4a": {"model": "Pixel 4a", "published_at": "2025-01-08"},
    "iphone_14_plus": {"model": "iPhone 14 Plus", "published_at": "2024-11-01"},
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_chunks(raw: bytes, source_id: str) -> list[dict]:
    document = html.fromstring(raw.decode("utf-8"))
    if source_id.startswith("pixel_"):
        roots = document.xpath("//article")
    else:
        roots = document.xpath("//div[contains(concat(' ', normalize-space(@class), ' '), ' main ')]")
    if len(roots) != 1:
        raise ValueError(f"Could not isolate source body: {source_id}")
    chunks, seen = [], set()
    for element in roots[0].xpath(".//h1|.//h2|.//h3|.//p|.//li"):
        if element.tag == "li" and element.xpath("./p|./ul|./ol"):
            continue
        value = " ".join(element.text_content().split())
        if element.tag == "li" and element.xpath(".//a") and len(value) < 100:
            continue
        if source_id == "iphone_14_plus" and (
                value.startswith("The serial number you entered")
                or value.startswith("We're sorry, there was a problem processing")):
            continue
        if not value or value in seen or len(value) < 18:
            continue
        seen.add(value)
        chunks.append({"field": element.tag.upper(), "text": value,
                       "chunk_sha256": sha256(value.encode("utf-8"))})
    if len(chunks) < 5:
        raise ValueError(f"Too few source paragraphs: {source_id}")
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    documents = []
    counts = {}
    source_hashes = {}
    for source_id, metadata in SOURCE_METADATA.items():
        folder = args.source_dir / source_id
        source_manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        raw = (folder / "source.html").read_bytes()
        if sha256(raw) != source_manifest["sha256"]:
            raise ValueError(f"Source hash mismatch: {source_id}")
        chunks = extract_chunks(raw, source_id)
        counts[source_id] = len(chunks)
        source_hashes[source_id] = source_manifest["sha256"]
        documents.append({"source_id": source_id, "publisher": source_manifest["publisher"],
                          "source_type": "MANUFACTURER_SERVICE_PROGRAM",
                          "model": metadata["model"], "published_at": metadata["published_at"],
                          "official_url": source_manifest["final_url"],
                          "retrieved_at_utc": source_manifest["retrieved_at_utc"],
                          "source_sha256": source_manifest["sha256"], "chunks": chunks})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(documents, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    index_bytes = args.output.read_bytes()
    manifest = {"status": "EXTRACTED_SOURCE_FIELDS", "document_count": len(documents),
                "chunk_counts": counts, "source_sha256": source_hashes,
                "index_sha256": sha256(index_bytes),
                "limitation": "Manufacturer service pages are not CPSC recalls; device eligibility requires official registration or inspection."}
    with args.manifest.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
