"""
test_scanned_parser.py
Tests parsers/scanned_parser.py — the OCR path. Requires tesseract and
poppler installed locally (see install notes) since this exercises the
real OCR engine, not a mock — OCR quality/confidence is exactly what
this module needs to be tested against.
"""

import pytest
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from pdf2image import convert_from_path

from parsers.scanned_parser import parse_scanned_pdf, ocr_page
from models.schemas import DocumentType


@pytest.fixture
def sample_scanned_pdf(tmp_path):
    """
    Simulates a 'scanned' PDF by rendering text onto an IMAGE first
    (not a real text layer), then embedding that image into a PDF —
    mimics what a real scanned document looks like to the parser.
    """
    img_path = tmp_path / "page.png"
    img = Image.new("RGB", (600, 200), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((10, 80), "Gas detector GD-02 calibration overdue", fill="black")
    img.save(img_path)

    pdf_path = tmp_path / "scanned_sample.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=(600, 200))
    c.drawImage(str(img_path), 0, 0, width=600, height=200)
    c.showPage()
    c.save()
    return str(pdf_path)


def test_parse_scanned_pdf_returns_correct_shape(sample_scanned_pdf):
    result = parse_scanned_pdf(sample_scanned_pdf, source_filename="scanned_sample.pdf")

    assert result.document_type == DocumentType.SCANNED_PDF
    assert result.page_count == 1
    assert result.ocr_confidence is not None  # OCR path always sets this
    assert 0.0 <= result.ocr_confidence <= 1.0


def test_parse_scanned_pdf_extracts_readable_text(sample_scanned_pdf):
    result = parse_scanned_pdf(sample_scanned_pdf)
    # OCR isn't perfect — check for a substring rather than exact match
    assert "GD-02" in result.raw_text or "GD" in result.raw_text


def test_ocr_page_returns_confidence_between_0_and_1(sample_scanned_pdf):
    pages = convert_from_path(sample_scanned_pdf)
    text, confidence = ocr_page(pages[0])
    assert 0.0 <= confidence <= 1.0
    assert isinstance(text, str)


def test_low_confidence_warning_does_not_crash(tmp_path, capsys):
    """A blank/near-blank page should produce low OCR confidence but
    must NOT raise — it should just warn and return an empty-ish result,
    since Step 7 puts the burden on the human reviewer, not a crash."""
    blank_img_path = tmp_path / "blank.png"
    Image.new("RGB", (600, 200), color="white").save(blank_img_path)

    pdf_path = tmp_path / "blank.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=(600, 200))
    c.drawImage(str(blank_img_path), 0, 0, width=600, height=200)
    c.showPage()
    c.save()

    result = parse_scanned_pdf(str(pdf_path))
    assert result.ocr_confidence is not None