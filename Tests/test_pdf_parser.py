"""
test_pdf_parser.py
Tests parsers/pdf_parser.py — the digital PDF path. Uses a generated
in-memory PDF (via reportlab) rather than a checked-in binary file, so
tests don't depend on a fixture file existing/being tracked in git.
"""

import pytest
import os
from reportlab.pdfgen import canvas

from parsers.pdf_parser import has_text_layer, extract_text, parse_digital_pdf
from models.schemas import DocumentType


@pytest.fixture
def sample_digital_pdf(tmp_path):
    """Creates a real, minimal digital PDF with actual text layer."""
    filepath = tmp_path / "sample.pdf"
    c = canvas.Canvas(str(filepath))
    c.drawString(100, 750, "Pump-04 bearing wear observed during inspection.")
    c.showPage()
    c.save()
    return str(filepath)


def test_has_text_layer_true_for_digital_pdf(sample_digital_pdf):
    assert has_text_layer(sample_digital_pdf) is True


def test_extract_text_returns_content(sample_digital_pdf):
    text = extract_text(sample_digital_pdf)
    assert "Pump-04" in text
    assert "bearing wear" in text


def test_parse_digital_pdf_returns_correct_shape(sample_digital_pdf):
    result = parse_digital_pdf(sample_digital_pdf, source_filename="sample.pdf")

    assert result.document_type == DocumentType.DIGITAL_PDF
    assert result.page_count == 1
    assert result.ocr_confidence is None  # digital path never sets this
    assert "Pump-04" in result.raw_text
    assert result.source_filename == "sample.pdf"


def test_parse_digital_pdf_generates_unique_document_id(sample_digital_pdf):
    result1 = parse_digital_pdf(sample_digital_pdf)
    result2 = parse_digital_pdf(sample_digital_pdf)
    # Same file parsed twice should still get distinct IDs — each ingestion
    # is a separate event in the KG, not a dedup key
    assert result1.document_id != result2.document_id