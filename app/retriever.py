"""
retriever.py
------------
Connects to the persisted ChromaDB vector store and exposes a single
retrieve() function used at runtime by the pipeline.

The collection must be populated first by running scripts/ingest.py.
If the database directory or collection does not exist, a clear RuntimeError
is raised so the user knows exactly what to do.

Effective-date filtering:
  Chunks from future-effective documents (e.g. the 2026 E-Commerce Amendment,
  effective 2027-01-01) carry in_force="false" in their metadata. This module
  filters them out at query time so they are never returned to the pipeline
  before their effective date. No re-ingestion is needed once the date passes
  — the comparison is recalculated on every call.
"""

import os
from datetime import date
from pathlib import Path

import chromadb

from app.embedder import embed

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# CONSUMERGUARD_CHROMA_DIR lets tests work on a copy of the knowledge base.
CHROMA_DIR = Path(os.environ.get("CONSUMERGUARD_CHROMA_DIR") or PROJECT_ROOT / "data" / "chroma_db")
COLLECTION_NAME = "consumer_laws"

# ---------------------------------------------------------------------------
# Module-level connection (lazy — initialised on first call to retrieve())
# ---------------------------------------------------------------------------

_collection = None


def _get_collection():
    global _collection
    if _collection is not None:
        return _collection

    if not CHROMA_DIR.exists():
        raise RuntimeError(
            f"ChromaDB directory not found at '{CHROMA_DIR}'.\n"
            "Run  python scripts/ingest.py  to build the knowledge base first."
        )

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME not in existing:
        raise RuntimeError(
            f"ChromaDB collection '{COLLECTION_NAME}' does not exist.\n"
            "Run  python scripts/ingest.py  to build the knowledge base first."
        )

    col = client.get_collection(COLLECTION_NAME)
    if col.count() == 0:
        raise RuntimeError(
            f"ChromaDB collection '{COLLECTION_NAME}' is empty.\n"
            "Run  python scripts/ingest.py  to populate it."
        )

    _collection = col
    return _collection


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _is_in_force(meta: dict) -> bool:
    """
    Determine whether a document is currently in force.
    Uses effective_date dynamically so future documents
    become eligible automatically when their date arrives.
    """
    effective_date_str = meta.get("effective_date", "")

    if not effective_date_str:
        return True

    try:
        effective_date = date.fromisoformat(effective_date_str)
        return effective_date <= date.today()
    except ValueError:
        return False

def retrieve(query: str, k: int = 5) -> list[dict]:
    """
    Retrieve the top-k most semantically similar chunks for a given query.

    Chunks from documents that are not yet in force (in_force="false") are
    excluded from the results regardless of semantic similarity.

    Returns a list of dicts, each with:
      - "text"             : the raw chunk text
      - "source"           : source filename
      - "document_title"   : full document title (or "" if not in manifest)
      - "short_name"       : short document name (or "")
      - "issuing_authority": issuing government body (or "")
      - "source_page"      : official source URL (or "")
      - "gazette_reference": gazette notification reference (or "")
      - "publication_date" : publication date ISO string (or "")
      - "effective_date"   : effective date ISO string (or "")
      - "source_type"      : "official_pdf" or "supplementary_txt" (or "")
      - "in_force"         : "true" or "false"
      - "distance"         : cosine distance (0 = identical, lower = more relevant)
    """
    collection = _get_collection()

    # Request more results than needed so filtering doesn't leave us short.
    # We fetch k*2 from ChromaDB then trim to k after filtering.
    fetch_k = min(k * 2, collection.count())
    query_vector = embed([query])  # returns [[float, ...]]

    results = collection.query(
        query_embeddings=query_vector,
        n_results=fetch_k,
        include=["documents", "metadatas", "distances"],
    )

    # Flatten the nested lists returned by ChromaDB
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    chunks = []
    for doc, meta, dist in zip(documents, metadatas, distances):
        if not _is_in_force(meta):
            continue  # Skip future-effective documents
        chunks.append(
            {
                "text":             doc,
                "source":           meta.get("source", "unknown"),
                "document_title":   meta.get("document_title", ""),
                "short_name":       meta.get("short_name", ""),
                "issuing_authority":meta.get("issuing_authority", ""),
                "source_page":      meta.get("source_page", ""),
                "gazette_reference":meta.get("gazette_reference", ""),
                "publication_date": meta.get("publication_date", ""),
                "effective_date":   meta.get("effective_date", ""),
                "source_type":      meta.get("source_type", ""),
                "in_force":         meta.get("in_force", "true"),
                "distance":         dist,
            }
        )
        if len(chunks) == k:
            break

    return chunks
