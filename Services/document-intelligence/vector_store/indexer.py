"""
indexer.py
Turns a DocumentIntelligenceResult (parsed doc + entities + rule facts)
into VectorRecords and writes them to the vector store. This is where
chunking and metadata-tagging decisions live — vector_store_client.py
only knows how to write, not what or why.
"""

import uuid
from typing import List

from models.schemas import DocumentIntelligenceResult, VectorRecord
from vector_store.vector_store_client import VectorStoreClient, get_embedding

CHUNK_SIZE = 500        # characters per chunk
CHUNK_OVERLAP = 50      # overlap between chunks so context isn't cut mid-sentence


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """
    Splits long document text into overlapping chunks before embedding.
    Why: embedding an entire multi-page PDF as one vector destroys
    similarity precision — a 10-page report about 5 different issues
    would never match a short, specific new complaint. Chunking keeps
    each vector representing one coherent idea.
    """
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def build_vector_records(result: DocumentIntelligenceResult) -> List[VectorRecord]:
    """
    Converts one DocumentIntelligenceResult into one or more VectorRecords,
    tagging each with equipment_type/equipment_id from the entity extraction
    step — this metadata is exactly what powers Step 3's structured filter
    at query time (see vector_store_client.query's `where` clause).
    """
    chunks = chunk_text(result.parsed_document.raw_text)
    records = []

    for chunk in chunks:
        embedding = get_embedding(chunk)
        records.append(VectorRecord(
            record_id=str(uuid.uuid4()),
            document_id=result.parsed_document.document_id,
            embedding=embedding,
            equipment_type=result.entities.equipment_type,
            equipment_id=result.entities.equipment_id,
            text_chunk=chunk,
            metadata={
                "source_filename": result.parsed_document.source_filename,
                "has_rule_facts": len(result.rule_facts) > 0,
            },
        ))

    return records


def index_document(result: DocumentIntelligenceResult) -> int:
    """
    Main entry point, called by main.py after parsing + extraction complete.
    Returns the number of chunks indexed (useful for logging/demo output).
    """
    client = VectorStoreClient()
    records = build_vector_records(result)

    for record in records:
        client.upsert(record)

    return len(records)


if __name__ == "__main__":
    # Smoke test with a fake result — doesn't require parsers/ or LLM calls
    from models.schemas import ParsedDocument, ExtractedEntities, DocumentType, EquipmentType

    fake_result = DocumentIntelligenceResult(
        parsed_document=ParsedDocument(
            document_id="doc_test_01",
            document_type=DocumentType.DIGITAL_PDF,
            raw_text="Pump-04 bearing wear observed during routine inspection.",
            page_count=1,
            source_filename="test_report.pdf",
        ),
        entities=ExtractedEntities(
            equipment_type=EquipmentType.CENTRIFUGAL_PUMP,
            equipment_id="P-04",
            source_document_id="doc_test_01",
        ),
    )

    count = index_document(fake_result)
    print(f"Indexed {count} chunk(s).")