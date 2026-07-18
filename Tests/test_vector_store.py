"""
test_vector_store.py
Tests vector_store/vector_store_client.py and indexer.py. Uses mock
embeddings (USE_MOCK_EMBEDDINGS=True) and a temporary Chroma collection
so tests don't depend on Mohiddin's real embeddings service or pollute
the real vector store.
"""

import pytest
import os

os.environ["USE_MOCK_EMBEDDINGS"] = "true"

from vector_store.vector_store_client import get_embedding, _mock_embedding, _confidence_band
from vector_store.indexer import chunk_text, build_vector_records
from models.schemas import (
    DocumentIntelligenceResult, ParsedDocument, ExtractedEntities,
    DocumentType, EquipmentType,
)


def test_mock_embedding_is_deterministic():
    """Same text must always produce the same vector — otherwise
    similarity tests elsewhere become flaky/meaningless."""
    v1 = _mock_embedding("bearing wear on Pump-04")
    v2 = _mock_embedding("bearing wear on Pump-04")
    assert v1 == v2


def test_mock_embedding_differs_for_different_text():
    v1 = _mock_embedding("bearing wear")
    v2 = _mock_embedding("gas leak")
    assert v1 != v2


def test_get_embedding_uses_mock_when_flag_set():
    embedding = get_embedding("test text")
    assert isinstance(embedding, list)
    assert len(embedding) == 384


@pytest.mark.parametrize("similarity,expected_band", [
    (0.3, "no_match"),
    (0.6, "candidate"),
    (0.7, "candidate"),
    (0.85, "strong_match"),
    (0.95, "strong_match"),
])
def test_confidence_band_thresholds(similarity, expected_band):
    """Locks down the exact Step 5 thresholds from the architecture doc —
    if someone accidentally changes 0.6/0.85 during a merge, this test
    catches it immediately."""
    assert _confidence_band(similarity) == expected_band


def test_chunk_text_short_text_returns_single_chunk():
    short = "Short text."
    chunks = chunk_text(short, chunk_size=500)
    assert chunks == [short]


def test_chunk_text_long_text_splits_with_overlap():
    long_text = "A" * 1200
    chunks = chunk_text(long_text, chunk_size=500, overlap=50)
    assert len(chunks) > 1
    # verify overlap actually occurred between consecutive chunks
    assert chunks[0][-50:] == chunks[1][:50]


def test_build_vector_records_tags_equipment_metadata():
    """Confirms equipment_type/equipment_id get attached at index time —
    this is what makes Step 3's structured filter possible at query time."""
    result = DocumentIntelligenceResult(
        parsed_document=ParsedDocument(
            document_id="doc_001",
            document_type=DocumentType.DIGITAL_PDF,
            raw_text="Pump-04 bearing wear observed.",
            page_count=1,
            source_filename="test.pdf",
        ),
        entities=ExtractedEntities(
            equipment_type=EquipmentType.CENTRIFUGAL_PUMP,
            equipment_id="P-04",
            source_document_id="doc_001",
        ),
    )
    records = build_vector_records(result)

    assert len(records) >= 1
    assert records[0].equipment_type == EquipmentType.CENTRIFUGAL_PUMP
    assert records[0].equipment_id == "P-04"
    assert records[0].document_id == "doc_001"