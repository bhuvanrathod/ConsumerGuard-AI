"""
embedder.py
-----------
Loads the all-MiniLM-L6-v2 Sentence Transformers model once (on first import)
and exposes a single embed() function used by both the ingestion script and the
runtime retrieval pipeline.
"""

from sentence_transformers import SentenceTransformer

# Load once at import time so repeated calls don't reload the model.
_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    """
    Embed a list of text strings.

    Returns a list of 384-dimensional float vectors (one per input text).
    """
    model = _get_model()
    vectors = model.encode(texts, convert_to_numpy=True)
    return vectors.tolist()
