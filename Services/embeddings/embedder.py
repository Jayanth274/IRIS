from typing import List
from Services.embeddings.config import MODEL_NAME, VECTOR_DIM

_model = None


def _load_model():
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
        except Exception as e:
            raise RuntimeError("sentence-transformers is required") from e
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed(text: str) -> List[float]:
    if not isinstance(text, str) or text.strip() == "":
        raise ValueError("text must be a non-empty string")

    model = _load_model()
    vec = model.encode(text)
    # ensure length
    vec_list = list(map(float, vec.tolist()))
    if len(vec_list) != VECTOR_DIM:
        raise RuntimeError(f"embedding dimension mismatch: expected {VECTOR_DIM}, got {len(vec_list)}")
    return vec_list
"""
Converts text (problem descriptions) into vectors.
Used in Step 4 of the pipeline (Similarity Ranking).
"""

from sentence_transformers import SentenceTransformer

from Services.embeddings.config import EMBEDDING_MODEL_NAME

_model = None  # lazy-loaded singleton, avoids reloading model on every call


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


def embed(text: str) -> list[float]:
    """
    Takes a problem description string, returns a fixed-length vector.
    Contract: output length always == VECTOR_DIM (384).
    """
    if not text or not text.strip():
        raise ValueError("embed() received empty text")

    model = _get_model()
    vector = model.encode(text)
    return vector.tolist()
