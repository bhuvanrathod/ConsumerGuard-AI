"""
ingest.py
---------
One-time script: reads every .pdf and .txt file in data/raw/, splits each into
overlapping chunks, embeds them, and upserts into a ChromaDB collection.

HOW TO RUN:
  python scripts/ingest.py

Re-running is safe — the collection is wiped and rebuilt cleanly each time.

METADATA:
  Each chunk is stored with the following metadata fields drawn from
  data/source_manifest.json (where available):
    source, document_title, short_name, issuing_authority, source_page,
    gazette_reference, publication_date, effective_date, source_type,
    in_force, chunk_index

  The `in_force` field is "true" for all currently effective documents and
  "false" for future-effective documents (e.g. the 2026 E-Commerce Amendment
  which takes effect on 2027-01-01). retriever.py reads this field to exclude
  not-yet-in-force chunks at query time — no re-ingestion is needed after the
  effective date passes.
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

# Allow importing from the project root when run as a script
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pymupdf as fitz  # PyMuPDF (use pymupdf import to avoid FutureWarning)
import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.embedder import embed

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

RAW_DIR = Path(os.environ.get("CONSUMERGUARD_RAW_DIR") or PROJECT_ROOT / "data" / "raw")
CHROMA_DIR = Path(os.environ.get("CONSUMERGUARD_CHROMA_DIR") or PROJECT_ROOT / "data" / "chroma_db")
MANIFEST_PATH = PROJECT_ROOT / "data" / "source_manifest.json"
# Metadata for documents added through the admin dashboard. Kept apart from the
# curated manifest so that file is never rewritten by the application.
UPLOADS_PATH = Path(
    os.environ.get("CONSUMERGUARD_UPLOADS_PATH") or PROJECT_ROOT / "data" / "uploaded_documents.json"
)
COLLECTION_NAME = "consumer_laws"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
EMBED_BATCH_SIZE = 64   # Number of chunks embedded in one call


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------

def extract_text_from_pdf(path: Path) -> str:
    """Extract all text from a PDF file using PyMuPDF."""
    doc = fitz.open(str(path))  # pymupdf.open() — same API as fitz.open()
    pages = []
    for page in doc:
        pages.append(page.get_text())
    doc.close()
    return "\n".join(pages)


def extract_text_from_txt(path: Path) -> str:
    """Read a plain-text file."""
    return path.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Manifest helpers
# ---------------------------------------------------------------------------

def load_uploads_index() -> dict:
    """Return admin-upload metadata keyed by filename ({} if none)."""
    if not UPLOADS_PATH.exists():
        return {}
    with open(UPLOADS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_manifest_index() -> dict:
    """
    Load data/source_manifest.json and return a dict keyed by local_filename.
    Each value is a flat dict of metadata fields safe for ChromaDB storage
    (all values are strings — None is replaced with "").
    """
    if not MANIFEST_PATH.exists():
        print(f"WARNING: source_manifest.json not found at {MANIFEST_PATH}.")
        print("         Chunks will be stored with filename-only metadata.")
        return {}

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    today = date.today()
    index = {}
    for entry in manifest.get("sources", []):
        filename = entry.get("local_filename", "")
        if not filename:
            continue

        effective_date_str = entry.get("effective_date") or ""
        # Determine whether the document is currently in force
        if effective_date_str:
            try:
                in_force = date.fromisoformat(effective_date_str) <= today
            except ValueError:
                in_force = True  # Unparseable date — treat as in force
        else:
            in_force = True

        primary = entry.get("primary_source") or {}

        index[filename] = {
            "document_title":   entry.get("document_title") or "",
            "short_name":       entry.get("short_name") or "",
            "issuing_authority":entry.get("issuing_authority") or "",
            "source_page":      primary.get("source_page") or "",
            "gazette_reference":entry.get("gazette_reference") or "",
            "publication_date": entry.get("publication_date") or "",
            "effective_date":   effective_date_str,
            "source_type":      entry.get("source_type") or "official_pdf",
            "in_force":         "true" if in_force else "false",
        }

    # Curated manifest entries always win over uploaded metadata.
    for filename, meta in load_uploads_index().items():
        index.setdefault(filename, meta)

    return index


# ---------------------------------------------------------------------------
# Single-document ingestion (used by main() and by the admin upload)
# ---------------------------------------------------------------------------

def ingest_file(collection, filepath: Path, manifest_index: dict) -> int:
    """
    Chunk, embed and upsert one document. Returns the number of chunks stored
    (0 when the file contains no extractable text).
    """
    if filepath.suffix.lower() == ".pdf":
        raw_text = extract_text_from_pdf(filepath)
    else:
        raw_text = extract_text_from_txt(filepath)

    if not raw_text.strip():
        return 0

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
    )
    chunks = splitter.split_text(raw_text)
    if not chunks:
        return 0

    # Per-chunk metadata — base fields + manifest fields (if available)
    manifest_meta = manifest_index.get(filepath.name, {})
    ids = [f"{filepath.name}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "source":           filepath.name,
            "chunk_index":      i,
            "document_title":   manifest_meta.get("document_title", ""),
            "short_name":       manifest_meta.get("short_name", ""),
            "issuing_authority":manifest_meta.get("issuing_authority", ""),
            "source_page":      manifest_meta.get("source_page", ""),
            "gazette_reference":manifest_meta.get("gazette_reference", ""),
            "publication_date": manifest_meta.get("publication_date", ""),
            "effective_date":   manifest_meta.get("effective_date", ""),
            "source_type":      manifest_meta.get("source_type", ""),
            "in_force":         manifest_meta.get("in_force", "true"),
        }
        for i in range(len(chunks))
    ]

    for batch_start in range(0, len(chunks), EMBED_BATCH_SIZE):
        batch_end = batch_start + EMBED_BATCH_SIZE
        batch_chunks = chunks[batch_start:batch_end]

        collection.upsert(
            ids=ids[batch_start:batch_end],
            documents=batch_chunks,
            embeddings=embed(batch_chunks),
            metadatas=metadatas[batch_start:batch_end],
        )

    return len(chunks)


# ---------------------------------------------------------------------------
# Main ingestion logic
# ---------------------------------------------------------------------------

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")

    # Only curated sources and admin uploads are eligible for ingestion.
    manifest_index = load_manifest_index()
    candidates = []
    for ext in ("*.pdf", "*.txt"):
        candidates.extend(sorted(RAW_DIR.glob(ext)))

    # Exclude metadata files that live in data/raw/ but aren't knowledge-base docs
    exclude_names = {"README.md", "fetch_log.json"}
    candidates = [f for f in candidates if f.name not in exclude_names]
    source_files = [f for f in candidates if f.name in manifest_index]
    unregistered_files = [f for f in candidates if f.name not in manifest_index]

    if not source_files:
        print(f"No registered .pdf or .txt files found in {RAW_DIR}")
        print("Register approved sources in data/source_manifest.json before ingesting.")
        sys.exit(1)

    print(f"Found {len(source_files)} source file(s) in {RAW_DIR}:")
    for f in source_files:
        print(f"  {f.name}")
    if unregistered_files:
        print(f"\nIgnoring {len(unregistered_files)} unregistered file(s):")
        for f in unregistered_files:
            print(f"  {f.name}")
    print()

    # Connect to (or create) ChromaDB
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    # Get or create the collection (delete first to avoid duplicate chunks on re-run)
    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing:
        client.delete_collection(COLLECTION_NAME)
        print(f"Existing collection '{COLLECTION_NAME}' cleared for fresh ingest.\n")

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    print(f"Manifest entries loaded: {len(manifest_index)}\n")

    # Process each file
    total_chunks = 0
    for filepath in source_files:
        print(f"Processing: {filepath.name}")

        try:
            count = ingest_file(collection, filepath, manifest_index)
        except Exception as exc:
            print(f"  ERROR reading {filepath.name}: {exc}")
            continue

        if not count:
            print(f"  WARNING: No text extracted from {filepath.name} — skipping.")
            continue

        print(f"  {count} chunk(s)")
        total_chunks += count

    print()
    print("=" * 50)
    print("INGESTION COMPLETE")
    print("=" * 50)
    print(f"  Documents processed : {len(source_files)}")
    print(f"  Total chunks stored : {total_chunks}")
    print(f"  ChromaDB location   : {CHROMA_DIR}")
    print()


if __name__ == "__main__":
    main()
