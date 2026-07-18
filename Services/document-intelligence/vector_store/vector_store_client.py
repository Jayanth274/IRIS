"""
vector_store_client.py
Thin wrapper around the embeddings service (Mohiddin) and the vector DB.
Nothing else in this codebase should call the embeddings API or the vector
DB directly — everyone goes through this client so a provider swap or
endpoint change is a one-file edit.
"""

import requests
import chromadb
from typing import List, Optional
from config.settings import (
    EMBEDDINGS_SERVICE_URL,
    VECTOR_STORE_URL,
    VECTOR_COLLECTION_NAME,
    USE_MOCK_EMBEDDINGS,
)
from models.schemas import VectorRecord


class EmbeddingError(Exception):
    pass


def get_embedding(text: str) -> List[float]:
    """
    Calls Mohiddin's embeddings service. Falls back to a mock (fixed-length
    random-but-deterministic vector) when USE_MOCK_EMBEDDINGS=True, so this
    service can be built and tested before his endpoint exists — per the
    workflow's 'use mock data so development can continue independently' rule.
    """
    if USE_MOCK_EMBEDDINGS:
        return _mock_embedding(text)

    try:
        response = requests.post(
            EMBEDDINGS_SERVICE_URL,
            json={"text": text},
            timeout=10,
        )
        response.raise_for_status()
        return response.json()["embedding"]
    except requests.RequestException as e:
        raise EmbeddingError(f"Embedding service call failed: {e}") from e


def _mock_embedding(text: str, dim: int = 384) -> List[float]:
    """Deterministic pseudo-embedding for offline dev — same text always
    produces the same vector, so similarity tests are still meaningful."""
    import hashlib
    seed = int(hashlib.md5(text.encode()).hexdigest(), 16)
    rng_values = [(seed >> i) % 1000 / 1000.0 for i in range(dim)]
    return rng_values


class VectorStoreClient:
    """Wraps the actual vector DB (Chroma here — swap freely, this is the
    only class that needs to change if the DB choice changes)."""

    def __init__(self):
        self._client = chromadb.PersistentClient(path=VECTOR_STORE_URL)
        self._collection = self._client.get_or_create_collection(
            name=VECTOR_COLLECTION_NAME
        )

    def upsert(self, record: VectorRecord) -> None:
        self._collection.upsert(
            ids=[record.record_id],
            embeddings=[record.embedding],
            documents=[record.text_chunk],
            metadatas=[{
                "document_id": record.document_id,
                "equipment_type": record.equipment_type.value if record.equipment_type else "unknown",
                "equipment_id": record.equipment_id or "unknown",
                **record.metadata,
            }],
        )

    def query(
        self,
        query_text: str,
        equipment_type: Optional[str] = None,
        top_k: int = 5,
    ) -> List[dict]:
        """
        Step 3 (Structured Filter) + Step 4 (Similarity Ranking) in one call:
        the `where` clause does the structured filter FIRST — narrows to
        matching equipment_type only — then Chroma ranks by embedding
        similarity WITHIN that filtered set. This is the direct implementation
        of the design principle: 'match structured fields first, then rank
        by similarity within that filtered set — not raw semantic search
        over everything.'
        """
        query_embedding = get_embedding(query_text)

        where_clause = {"equipment_type": equipment_type} if equipment_type else None

        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_clause,
        )

        return self._format_results(results)

    @staticmethod
    def _format_results(raw_results: dict) -> List[dict]:
        formatted = []
        ids = raw_results.get("ids", [[]])[0]
        distances = raw_results.get("distances", [[]])[0]
        metadatas = raw_results.get("metadatas", [[]])[0]
        documents = raw_results.get("documents", [[]])[0]

        for i, record_id in enumerate(ids):
            similarity = 1 - distances[i]  # Chroma returns distance; invert to similarity
            formatted.append({
                "record_id": record_id,
                "similarity": round(similarity, 4),
                "confidence_band": _confidence_band(similarity),
                "metadata": metadatas[i],
                "text_chunk": documents[i],
            })
        return formatted


def _confidence_band(similarity: float) -> str:
    """Step 5 (Confidence Banding) from the architecture doc."""
    if similarity < 0.6:
        return "no_match"
    elif similarity < 0.85:
        return "candidate"
    else:
        return "strong_match"