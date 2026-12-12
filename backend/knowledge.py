"""
knowledge.py
------------
Knowledge-base operations behind the admin dashboard and the public source list:
catalogue, upload, removal, full re-ingestion and retrieval diagnostics.

Safety rules:
  - Removing a document moves its file to data/removed/ — nothing is destroyed.
  - A full re-ingest first copies the ChromaDB folder to a timestamped backup.
  - Write operations run one at a time.
"""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List

import pymupdf

from app import citations, retriever
from scripts import ingest

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_SUFFIXES = {".pdf", ".txt"}
_NON_DOCUMENTS = {"README.md", "fetch_log.json"}

_write_lock = threading.Lock()


class KnowledgeError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


@contextlib.contextmanager
def _exclusive():
    if not _write_lock.acquire(blocking=False):
        raise KnowledgeError("Another knowledge-base operation is already running.", 409)
    try:
        yield
    finally:
        _write_lock.release()


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------

def chunk_count() -> int:
    return retriever._get_collection().count()


def list_documents() -> List[dict]:
    """One entry per document currently stored in ChromaDB."""
    collection = retriever._get_collection()
    metadatas = collection.get(include=["metadatas"]).get("metadatas", [])
    uploads = ingest.load_uploads_index()

    documents: dict = {}
    for meta in metadatas:
        source = meta.get("source", "unknown")
        if source not in documents:
            documents[source] = {
                "filename": source,
                "document_title": meta.get("document_title", ""),
                "short_name": meta.get("short_name", ""),
                "source_type": meta.get("source_type", ""),
                "issuing_authority": meta.get("issuing_authority", ""),
                "gazette_reference": meta.get("gazette_reference", ""),
                "publication_date": meta.get("publication_date", ""),
                "effective_date": meta.get("effective_date", ""),
                "source_page": meta.get("source_page", ""),
                "in_force": retriever._is_in_force(meta),
                "uploaded": source in uploads,
                "chunk_count": 0,
            }
        documents[source]["chunk_count"] += 1

    return sorted(
        documents.values(),
        key=lambda d: (d["document_title"] or d["filename"]).lower(),
    )


# ---------------------------------------------------------------------------
# Upload / removal
# ---------------------------------------------------------------------------

def _safe_filename(name: str) -> str:
    base = Path(name.replace("\\", "/")).name
    stem, suffix = Path(base).stem, Path(base).suffix.lower()
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")[:80]
    if suffix not in ALLOWED_SUFFIXES:
        raise KnowledgeError("Only .pdf and .txt documents are accepted.", 415)
    if not stem:
        raise KnowledgeError("The file name must contain letters or numbers.")
    return stem + suffix


def _require_pdf_text(content: bytes) -> None:
    """
    Open the PDF from memory before anything is written. (On Windows a damaged
    file opened from disk stays locked, so it could not be cleaned up.)
    """
    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            has_text = any(page.get_text().strip() for page in document)
    except Exception as exc:
        raise KnowledgeError("The PDF is damaged or password protected.", 422) from exc
    if not has_text:
        raise KnowledgeError(
            "No text could be extracted from this document. Scanned PDFs need OCR first.", 422
        )


def _save_uploads(index: dict) -> None:
    ingest.UPLOADS_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = ingest.UPLOADS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(ingest.UPLOADS_PATH)


def upload_document(
    filename: str,
    content: bytes,
    document_title: str,
    issuing_authority: str = "",
    effective_date: str = "",
    source_page: str = "",
) -> dict:
    name = _safe_filename(filename)
    title = document_title.strip()
    if not title:
        raise KnowledgeError("A document title is required.")
    if not content:
        raise KnowledgeError("The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise KnowledgeError("The file is larger than the 20 MB limit.", 413)
    if name.endswith(".pdf"):
        if not content.startswith(b"%PDF"):
            raise KnowledgeError("The file is not a valid PDF.", 415)
        _require_pdf_text(content)
    else:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            raise KnowledgeError("Text documents must be UTF-8 encoded.", 415)
        if not text.strip():
            raise KnowledgeError("No text could be extracted from this document.", 422)

    effective_date = effective_date.strip()
    if effective_date:
        try:
            date.fromisoformat(effective_date)
        except ValueError:
            raise KnowledgeError("Effective date must use the YYYY-MM-DD format.")
    source_page = source_page.strip()
    if source_page and not re.match(r"https?://", source_page, re.IGNORECASE):
        raise KnowledgeError("The source URL must start with http:// or https://.")

    with _exclusive():
        target = ingest.RAW_DIR / name
        collection = retriever._get_collection()
        if target.exists() or collection.get(where={"source": name}, limit=1)["ids"]:
            raise KnowledgeError(f"A document named '{name}' already exists.", 409)

        previous_uploads = ingest.load_uploads_index()
        metadata = {
            "document_title": title,
            "short_name": "",
            "issuing_authority": issuing_authority.strip(),
            "source_page": source_page,
            "gazette_reference": "",
            "publication_date": "",
            "effective_date": effective_date,
            "source_type": "admin_upload",
            "in_force": "false" if effective_date and date.fromisoformat(effective_date) > date.today() else "true",
        }

        ingest.RAW_DIR.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        try:
            _save_uploads({**previous_uploads, name: metadata})
            count = ingest.ingest_file(collection, target, ingest.load_manifest_index())
            if not count:
                raise KnowledgeError("No text could be extracted from this document.", 422)
        except Exception as exc:
            # Roll back so a failed upload leaves nothing half-indexed.
            collection.delete(where={"source": name})
            target.unlink(missing_ok=True)
            _save_uploads(previous_uploads)
            if isinstance(exc, KnowledgeError):
                raise
            raise KnowledgeError("The document could not be read and was not added.", 422) from exc

        citations.clear_cache()
    return {"filename": name, "chunk_count": count}


def delete_document(filename: str) -> dict:
    with _exclusive():
        collection = retriever._get_collection()
        ids = collection.get(where={"source": filename}, include=[])["ids"]
        if not ids:
            raise KnowledgeError("Document not found in the knowledge base.", 404)
        if len(ids) >= collection.count():
            raise KnowledgeError("The last remaining document cannot be removed.", 409)

        collection.delete(ids=ids)

        archived = ""
        # The name came from ChromaDB metadata; Path(...).name keeps it inside RAW_DIR.
        source = ingest.RAW_DIR / Path(filename).name
        if source.is_file() and source.name not in _NON_DOCUMENTS:
            removed_dir = ingest.RAW_DIR.parent / "removed"
            removed_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            destination = removed_dir / f"{stamp}_{source.name}"
            shutil.move(str(source), destination)
            archived = destination.name

        uploads = ingest.load_uploads_index()
        if uploads.pop(filename, None) is not None:
            _save_uploads(uploads)

        citations.clear_cache()
    return {"filename": filename, "chunks_removed": len(ids), "archived_as": archived}


# ---------------------------------------------------------------------------
# Re-ingestion
# ---------------------------------------------------------------------------

def reingest() -> dict:
    """Back up ChromaDB, then rebuild the collection from data/raw/."""
    with _exclusive():
        backup_name = ""
        if ingest.CHROMA_DIR.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = ingest.CHROMA_DIR.parent / f"{ingest.CHROMA_DIR.name}_backup_{stamp}"
            shutil.copytree(ingest.CHROMA_DIR, backup, dirs_exist_ok=True)
            backup_name = backup.name

        output = io.StringIO()
        try:
            with contextlib.redirect_stdout(output):
                ingest.main()
        except SystemExit as exc:
            raise KnowledgeError(output.getvalue().strip() or "Ingestion failed.", 500) from exc
        finally:
            # The old collection handle is invalid once the collection is rebuilt.
            retriever._collection = None
            citations.clear_cache()

        text = output.getvalue()
        return {
            "status": "partial" if "ERROR" in text else "success",
            "output": text,
            "backup": backup_name,
        }


def fetch_sources() -> dict:
    """Run scripts/fetch_sources.py, which only downloads allow-listed URLs."""
    with _exclusive():
        script = Path(ingest.__file__).with_name("fetch_sources.py")
        try:
            process = subprocess.run(
                [sys.executable, str(script)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=200, cwd=str(script.parent.parent),
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
        except subprocess.TimeoutExpired as exc:
            raise KnowledgeError("The download timed out.", 504) from exc
        citations.clear_cache()
        output = process.stdout
        if process.stderr.strip():
            output = f"{output}\n{process.stderr}"
        return {
            "status": "success" if process.returncode == 0 else "partial",
            "output": output,
        }


# ---------------------------------------------------------------------------
# Retrieval diagnostics (no LLM call)
# ---------------------------------------------------------------------------

def diagnose(query: str, k: int) -> List[dict]:
    chunks = retriever.retrieve(query, k=k)
    results = []
    for rank, chunk in enumerate(chunks, start=1):
        location = citations.locate(chunk["source"], chunk["text"])
        results.append({
            "rank": rank,
            "source": chunk["source"],
            "document_title": chunk.get("document_title", ""),
            "page": location.get("page"),
            "section": location.get("section"),
            "distance": round(float(chunk["distance"]), 4),
            "excerpt": chunk["text"],
        })
    return results
