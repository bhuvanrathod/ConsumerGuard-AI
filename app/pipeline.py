"""
pipeline.py
-----------
Orchestrates the full RAG pipeline:
  1. Retrieve relevant chunks from ChromaDB.
  2. Add page / section locations to each chunk.
  3. Build a structured prompt from the complaint + chunks.
  4. Call Gemini to generate the answer.
  5. Return the answer text and unique source metadata dicts.

Also exposes run_followup() for conversational follow-up questions.

Failures are raised as app.errors.PipelineError (a RuntimeError subclass).

Usage:
    from app.pipeline import run, run_followup
    result = run("My mobile phone stopped working after two days.")
    followup = run_followup(
        original_complaint="My mobile phone stopped working...",
        followup_question="Can I claim compensation for the inconvenience?",
        chat_history=[{"role": "assistant", "content": result["answer"]}],
    )
"""

from app import citations, prompt_builder, retriever
from app.errors import RetrievalError, classify_generation_error

TOP_K = 5
# How much of the original complaint is added to a follow-up search query.
_COMPLAINT_QUERY_CHARS = 300

_SOURCE_FIELDS = (
    "document_title", "short_name", "issuing_authority", "source_page",
    "gazette_reference", "publication_date", "effective_date", "source_type",
)


def run(complaint: str) -> dict:
    """
    Run the full RAG pipeline for a consumer complaint.

    Parameters
    ----------
    complaint : str
        The raw complaint text from the user.

    Returns
    -------
    dict with keys:
        "answer"  : str        — the structured Gemini response (markdown)
        "sources" : list[dict] — one dict per document, in order of first
                                 appearance, holding the document metadata and a
                                 "passages" list of the retrieved evidence
                                 (ref, page, section, distance, excerpt).
    """
    # 1-2. Retrieve top-K relevant chunks and locate them
    chunks = _retrieve(complaint, TOP_K)

    # 3. Build the prompt
    prompt = prompt_builder.build_prompt(complaint, chunks)

    # 4. Call the LLM
    answer = _generate(prompt)

    # 5. Collect sources
    return {"answer": answer, "sources": _collect_sources(chunks)}


def run_followup(
    original_complaint: str,
    followup_question: str,
    chat_history: list[dict],
    k: int = 5,
) -> dict:
    """
    Run the RAG pipeline for a follow-up question in an ongoing conversation.

    Retrieves fresh chunks for the follow-up question (on its own and combined
    with the original complaint, so short questions such as "Can I get a
    refund?" keep their subject), builds a conversational prompt that includes
    the original complaint and recent chat history, and calls the LLM.

    Parameters
    ----------
    original_complaint : str
        The original complaint from the start of the session.
    followup_question : str
        The user's new question.
    chat_history : list[dict]
        Previous turns: [{"role": "user"|"assistant", "content": str}, ...]
    k : int
        Number of chunks to retrieve.

    Returns
    -------
    dict with keys:
        "answer"  : str        — the Gemini response (markdown)
        "sources" : list[dict] — same shape as run()
    """
    chunks = _retrieve_for_followup(original_complaint, followup_question, k)

    # Build the follow-up prompt
    prompt = prompt_builder.build_followup_prompt(
        original_complaint=original_complaint,
        followup_question=followup_question,
        context_chunks=chunks,
        chat_history=chat_history,
    )

    # Call the LLM
    answer = _generate(prompt)

    return {"answer": answer, "sources": _collect_sources(chunks)}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _retrieve(query: str, k: int) -> list[dict]:
    try:
        chunks = retriever.retrieve(query, k=k)
    except Exception as exc:
        raise RetrievalError() from exc
    for chunk in chunks:
        chunk.update(citations.locate(chunk.get("source", ""), chunk.get("text", "")))
    return chunks


def _retrieve_for_followup(original_complaint: str, question: str, k: int) -> list[dict]:
    """Alternate results of the question-only and complaint-aware searches."""
    direct = _retrieve(question, k)
    complaint = original_complaint.strip()[:_COMPLAINT_QUERY_CHARS]
    if not complaint:
        return direct
    contextual = _retrieve(f"{question}\n{complaint}", k)

    merged: list[dict] = []
    seen: set = set()
    for pair in zip(contextual + [None] * k, direct + [None] * k):
        for chunk in pair:
            if chunk is None:
                continue
            key = (chunk.get("source"), chunk.get("text"))
            if key not in seen:
                seen.add(key)
                merged.append(chunk)
    return merged[:k]


def _generate(prompt: str) -> str:
    try:
        # Imported here so a missing API key is reported like other AI failures.
        from app import llm

        return llm.generate(prompt)
    except Exception as exc:
        raise classify_generation_error(exc) from exc


def _collect_sources(chunks: list[dict]) -> list[dict]:
    """
    Group chunks by document, preserving order of first appearance.

    Passage "ref" numbers match the [Source N] markers given to the model.
    """
    by_file: dict[str, dict] = {}
    for ref, chunk in enumerate(chunks, start=1):
        filename = chunk.get("source", "unknown")
        source = by_file.get(filename)
        if source is None:
            source = by_file[filename] = {
                "source": filename,
                **{field: chunk.get(field, "") for field in _SOURCE_FIELDS},
                "in_force": chunk.get("in_force", "true"),
                "passages": [],
            }
        distance = chunk.get("distance")
        source["passages"].append({
            "ref": ref,
            "page": chunk.get("page"),
            "section": chunk.get("section"),
            "section_label": chunk.get("section_label"),
            "distance": round(float(distance), 4) if distance is not None else None,
            "excerpt": chunk.get("text", ""),
        })
    return list(by_file.values())
