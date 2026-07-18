"""
scanned_parser.py
Handles image-only PDFs (scanned documents with no embedded text layer)
via OCR. Slower and less accurate than pdf_parser.py by nature — used
only when has_text_layer() in pdf_parser.py returns False.
"""

import uuid
import pytesseract
from pdf2image import convert_from_path
from typing import Optional

from models.schemas import ParsedDocument, DocumentType
from config.settings import OCR_MIN_CONFIDENCE


def ocr_page(image) -> tuple[str, float]:
    """
    Runs Tesseract on a single page image. Returns both the extracted
    text and a confidence score — the confidence matters because a low
    score means the OCR output is unreliable and shouldn't be trusted
    the same way as a clean digital-PDF extraction downstream.
    """
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)

    words = []
    confidences = []
    for i, word in enumerate(data["text"]):
        if word.strip():
            words.append(word)
            conf = int(data["conf"][i])
            if conf >= 0:  # -1 means "no confidence available", skip it
                confidences.append(conf)

    page_text = " ".join(words)
    avg_confidence = (sum(confidences) / len(confidences) / 100) if confidences else 0.0
    return page_text, avg_confidence


def parse_scanned_pdf(filepath: str, source_filename: Optional[str] = None) -> ParsedDocument:
    """
    Main entry point, called by main.py when has_text_layer() (from
    pdf_parser.py) returns False. Returns the SAME ParsedDocument shape
    as parse_digital_pdf — downstream code branches on nothing, it just
    consumes ParsedDocument either way.
    """
    pages = convert_from_path(filepath, dpi=300)  # 300 dpi = good OCR accuracy/speed tradeoff

    page_texts = []
    page_confidences = []

    for page_image in pages:
        text, confidence = ocr_page(page_image)
        page_texts.append(text)
        page_confidences.append(confidence)

    full_text = "\f".join(page_texts)
    overall_confidence = sum(page_confidences) / len(page_confidences) if page_confidences else 0.0

    if overall_confidence < OCR_MIN_CONFIDENCE:
        # Don't silently hand low-quality OCR text downstream — flag it so
        # extraction/ and the human reviewer (Step 7) know to distrust it
        print(f"WARNING: OCR confidence {overall_confidence:.2f} below threshold "
              f"{OCR_MIN_CONFIDENCE} for {source_filename or filepath}")

    return ParsedDocument(
        document_id=str(uuid.uuid4()),
        document_type=DocumentType.SCANNED_PDF,
        raw_text=full_text,
        page_count=len(pages),
        ocr_confidence=round(overall_confidence, 3),
        source_filename=source_filename or filepath.split("/")[-1],
    )


if __name__ == "__main__":
    import sys
    test_path = sys.argv[1] if len(sys.argv) > 1 else "sample_scanned.pdf"
    result = parse_scanned_pdf(test_path)
    print(f"Parsed {result.page_count} pages, OCR confidence: {result.ocr_confidence}")