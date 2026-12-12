"""
fetch_sources.py
----------------
Stage 2b of the ConsumerGuard AI knowledge base build.

WHAT THIS SCRIPT DOES:
  - Reads data/source_manifest.json to find every approved official PDF source.
  - Downloads each PDF to data/raw/ using the verified pdf_url.
  - Calculates a SHA-256 hash of the downloaded content.
  - Skips any document whose hash has not changed since the last run.
  - If a document HAS changed, renames the previous version to a dated backup
    before saving the new one — the old copy is never silently overwritten.
  - Saves a metadata file (data/raw/fetch_log.json) recording the URL, hash,
    retrieval timestamp, file size, and download status for every source.
  - Prints a clear summary at the end: what was downloaded, skipped, or failed.

WHAT THIS SCRIPT DOES NOT DO:
  - It does not validate that a downloaded PDF is legally authentic.
    A successful HTTP 200 response only means the server returned a file.
    Always compare the downloaded PDF against the official Gazette manually.
  - It does not create supplementary TXT files (that is Stage 2c).
  - It does not embed or store anything in ChromaDB (that is Stage 3).
  - It does not bypass robots.txt or any website restrictions.
    All URLs are from the official allowlist in source_manifest.json only.

HOW TO RUN:
  python scripts/fetch_sources.py

HOW TO TEST (dry run — no downloads):
  python scripts/fetch_sources.py --dry-run
"""

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Paths are relative to the project root (the folder containing this script's
# parent directory). We resolve them so the script works from any directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = PROJECT_ROOT / "data" / "source_manifest.json"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
FETCH_LOG_PATH = RAW_DIR / "fetch_log.json"

# HTTP settings
REQUEST_TIMEOUT_SECONDS = 30       # Give up if the server takes longer than this
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB — a reasonable ceiling for legal PDFs

# The first 4 bytes of a valid PDF file are always "%PDF"
PDF_MAGIC_BYTES = b"%PDF"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sha256_of_bytes(data: bytes) -> str:
    """Return the SHA-256 hex digest of a byte string."""
    return hashlib.sha256(data).hexdigest()


def sha256_of_file(path: Path) -> str:
    """Return the SHA-256 hex digest of a file on disk."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_pdf_bytes(data: bytes) -> bool:
    """Return True if the first 4 bytes look like a PDF file."""
    return data[:4] == PDF_MAGIC_BYTES


def load_fetch_log() -> dict:
    """
    Load the existing fetch log from disk.
    The log records what was last downloaded for each source id.
    Returns an empty dict if the log does not exist yet.
    """
    if FETCH_LOG_PATH.exists():
        with open(FETCH_LOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_fetch_log(log: dict) -> None:
    """Write the fetch log to disk as formatted JSON."""
    with open(FETCH_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)


def backup_existing_file(path: Path) -> Path:
    """
    Rename path to a dated backup so it is never silently overwritten.
    Example: cpa_2019.pdf → cpa_2019.pdf.backup_20261118T143022Z
    Returns the backup path.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = path.with_suffix(path.suffix + f".backup_{timestamp}")
    path.rename(backup_path)
    return backup_path


# ---------------------------------------------------------------------------
# Core download logic
# ---------------------------------------------------------------------------

def download_source(source: dict, fetch_log: dict, dry_run: bool) -> dict:
    """
    Attempt to download a single source entry.

    Returns a result dict describing what happened:
      status: "downloaded" | "skipped_unchanged" | "downloaded_not_yet_in_force"
              | "skipped_no_url" | "failed"
      message: human-readable explanation
      hash: SHA-256 hex string (if downloaded or already on disk)
    """
    source_id = source["id"]
    primary = source.get("primary_source", {})
    pdf_url = primary.get("pdf_url")
    local_filename = source.get("local_filename")
    local_path = RAW_DIR / local_filename

    # --- Guard: no PDF URL ---
    if not pdf_url:
        return {
            "status": "skipped_no_url",
            "message": "No pdf_url in manifest — this is a supplementary TXT source.",
        }

    # --- Note: future-effective documents are downloaded now so they are ready
    #     when their effective date arrives. The in_force flag is set in ChromaDB
    #     metadata by ingest.py, and retriever.py filters them out at query time. ---
    effective_date_str = source.get("effective_date", "")
    not_yet_in_force = bool(
        effective_date_str
        and effective_date_str > datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )

    # --- Dry run: just report what would happen ---
    if dry_run:
        already_exists = local_path.exists()
        return {
            "status": "dry_run",
            "message": (
                f"Would download from {pdf_url}\n"
                f"  -> {local_path}\n"
                f"  File already on disk: {already_exists}"
            ),
        }

    # --- Attempt download ---
    print(f"  Downloading: {pdf_url}")
    try:
        response = requests.get(
            pdf_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            stream=True,
            headers={"User-Agent": "ConsumerGuardAI-KnowledgeBaseBuilder/1.0"},
        )
        response.raise_for_status()

        # Read content, enforcing the size limit
        content = b""
        for chunk in response.iter_content(chunk_size=65536):
            content += chunk
            if len(content) > MAX_FILE_SIZE_BYTES:
                return {
                    "status": "failed",
                    "message": (
                        f"Download aborted: response exceeded {MAX_FILE_SIZE_BYTES // (1024*1024)} MB limit. "
                        "This is unexpected for a legal PDF. Check the URL."
                    ),
                }

    except requests.exceptions.Timeout:
        return {"status": "failed", "message": f"Request timed out after {REQUEST_TIMEOUT_SECONDS}s."}
    except requests.exceptions.ConnectionError as e:
        return {"status": "failed", "message": f"Connection error: {e}"}
    except requests.exceptions.HTTPError as e:
        return {"status": "failed", "message": f"HTTP error: {e}"}
    except requests.exceptions.RequestException as e:
        return {"status": "failed", "message": f"Request failed: {e}"}

    # --- Verify the response is actually a PDF, not an HTML error page ---
    if not is_pdf_bytes(content):
        snippet = content[:200].decode("utf-8", errors="replace")
        return {
            "status": "failed",
            "message": (
                "Response does not start with %PDF — the server may have returned "
                "an error page or login redirect instead of the document.\n"
                f"  Response preview: {snippet!r}"
            ),
        }

    # --- Hash comparison: skip if unchanged ---
    new_hash = sha256_of_bytes(content)
    previous_entry = fetch_log.get(source_id, {})
    previous_hash = previous_entry.get("hash")

    if local_path.exists() and previous_hash == new_hash:
        return {
            "status": "skipped_unchanged",
            "message": "SHA-256 hash matches previous download. File is unchanged.",
            "hash": new_hash,
        }

    # --- Back up the previous version if it exists and has changed ---
    if local_path.exists():
        backup_path = backup_existing_file(local_path)
        print(f"  Document changed — backed up previous version to: {backup_path.name}")

    # --- Write the new file ---
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with open(local_path, "wb") as f:
        f.write(content)

    if not_yet_in_force:
        return {
            "status": "downloaded_not_yet_in_force",
            "message": (
                f"Saved to {local_path.name} ({len(content):,} bytes). "
                f"NOTE: effective date {effective_date_str} is in the future. "
                "This document has been ingested but will be excluded from retrieval "
                "until its effective date. No re-ingestion needed after that date."
            ),
            "hash": new_hash,
            "file_size_bytes": len(content),
        }

    return {
        "status": "downloaded",
        "message": f"Saved to {local_path.name} ({len(content):,} bytes).",
        "hash": new_hash,
        "file_size_bytes": len(content),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Download official PDFs listed in data/source_manifest.json."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be downloaded without actually downloading anything.",
    )
    args = parser.parse_args()

    if args.dry_run:
        print("=== DRY RUN — no files will be downloaded ===\n")

    # Load manifest
    if not MANIFEST_PATH.exists():
        print(f"ERROR: Manifest not found at {MANIFEST_PATH}")
        sys.exit(1)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    sources = manifest.get("sources", [])
    fetch_log = load_fetch_log()

    # Counters for the final summary
    counts = {"downloaded": 0, "downloaded_not_yet_in_force": 0,
              "skipped_unchanged": 0, "skipped_no_url": 0, "failed": 0, "dry_run": 0}
    retrieval_timestamp = datetime.now(timezone.utc).isoformat()

    for source in sources:
        source_id = source["id"]
        title = source.get("short_name", source_id)
        source_type = source.get("source_type", "official_pdf")

        # Skip supplementary TXT entries entirely — they have no pdf_url
        if source_type == "supplementary_txt":
            print(f"[SKIP — supplementary TXT] {title}")
            counts["skipped_no_url"] += 1
            continue

        print(f"[{title}]")
        result = download_source(source, fetch_log, dry_run=args.dry_run)
        status = result["status"]
        counts[status] = counts.get(status, 0) + 1
        print(f"  -> {status.upper()}: {result['message']}")

        # Update the fetch log for this source (skip on dry run)
        if not args.dry_run and status in ("downloaded", "downloaded_not_yet_in_force", "skipped_unchanged"):
            fetch_log[source_id] = {
                "source_id": source_id,
                "document_title": source.get("document_title"),
                "local_filename": source.get("local_filename"),
                "pdf_url": source.get("primary_source", {}).get("pdf_url"),
                "retrieval_timestamp": retrieval_timestamp,
                "hash": result.get("hash"),
                "file_size_bytes": result.get("file_size_bytes"),
                "status": status,
                "effective_date": source.get("effective_date"),
                "gazette_reference": source.get("gazette_reference"),
            }

        print()
        time.sleep(1)  # Be a polite HTTP client — 1 second between requests

    # Save updated fetch log
    if not args.dry_run:
        save_fetch_log(fetch_log)
        print(f"Fetch log saved to: {FETCH_LOG_PATH}\n")

    # Print summary
    print("=" * 50)
    print("SUMMARY")
    print("=" * 50)
    print(f"  Downloaded (in force):        {counts['downloaded']}")
    print(f"  Downloaded (not yet in force):{counts['downloaded_not_yet_in_force']}")
    print(f"  Skipped (unchanged):          {counts['skipped_unchanged']}")
    print(f"  Skipped (no PDF URL / TXT):   {counts['skipped_no_url']}")
    print(f"  Failed:                       {counts['failed']}")
    if args.dry_run:
        print(f"  Dry-run checks:              {counts['dry_run']}")
    print()

    if counts["failed"] > 0:
        print("WARNING: Some downloads failed. Check the messages above.")
        print("  Possible causes: URL changed, server unreachable, or server returned an HTML page.")
        print("  Recommendation: visit the source_page URL in a browser and verify the PDF link.")
        sys.exit(1)


if __name__ == "__main__":
    main()
