"""
pdf_parser.py
Extracts text and basic layout info (tables) from digital PDFs — files
that already have an embedded text layer, so no OCR is needed. This is
the fast, high-accuracy path; scanned_parser.py handles the image-only case.
"""

import uuid
import pdfplumber
from typing import Optional

from models.schemas import ParsedDocument, DocumentType


def has_text_layer(filepath: str, sample_pages: int = 2) -> bool:
    """
    Cheap pre-check: does this PDF have real extractable text, or is it
    just scanned images with no text layer? Used by main.py to decide
    whether to route to pdf_parser or scanned_parser.
    """
    with pdfplumber.open(filepath) as pdf:
        pages_to_check = pdf.pages[:sample_pages]
        for page in pages_to_check:
            text = page.extract_text()
            if text and len(text.strip()) > 20:
                return True
    return False


def extract_text(filepath: str) -> str:
    """Pulls raw text from every page, page breaks preserved with \\f
    so downstream code can still tell where one page ends and another
    begins if needed (e.g. citing 'see page 4')."""
    full_text = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            full_text.append(page_text)
    return "\f".join(full_text)


def extract_tables(filepath: str) -> list:
    """
    Pulls structured tables separately from prose text — important because
    regulation documents and inspection logs often put the actual rule
    values (intervals, thresholds) inside tables, which extract_text()
    alone can mangle into unreadable rows of numbers.
    """
    all_tables = []
    with pdfplumber.open(filepath) as pdf:
        for page_num, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            for table in tables:
                all_tables.append({
                    "page": page_num + 1,
                    "rows": table,
                })
    return all_tables


def parse_digital_pdf(filepath: str, source_filename: Optional[str] = None) -> ParsedDocument:
    """
    Main entry point, called by main.py once has_text_layer() confirms
    this file doesn't need OCR. Returns a ParsedDocument matching the
    shared schema — same shape scanned_parser.py returns, so everything
    downstream (extraction/, vector_store/) doesn't care which path a
    document took to get here.
    """
    with pdfplumber.open(filepath) as pdf:
        page_count = len(pdf.pages)

    raw_text = extract_text(filepath)

    return ParsedDocument(
        document_id=str(uuid.uuid4()),
        document_type=DocumentType.DIGITAL_PDF,
        raw_text=raw_text,
        page_count=page_count,
        ocr_confidence=None,  # not applicable — no OCR was used
        source_filename=source_filename or filepath.split("/")[-1],
    )


if __name__ == "__main__":
    # Smoke test — point at any local PDF for a quick manual check
    import sys
    test_path = sys.argv[1] if len(sys.argv) > 1 else "sample.pdf"
    result = parse_digital_pdf(test_path)
    print(f"Parsed {result.page_count} pages, {len(result.raw_text)} chars extracted.")