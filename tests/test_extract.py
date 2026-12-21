import sys
import types
from pathlib import Path

import pytest
from pypdf import PdfWriter

from pipeline import extract
from pipeline.extract import extract_document


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FOLDER = PROJECT_ROOT / "data" / "raw"

# Every result dictionary must have exactly these keys.
RESULT_KEYS = {
    "filename", "file_type", "source_path", "status", "error",
    "warnings", "details", "parts", "text",
}


def ocr_is_available():
    """True if the real OCR libraries are installed and Tesseract can be found."""
    try:
        from pipeline.ocr import find_tesseract
    except ImportError:                      # PyMuPDF or pytesseract is missing
        return False
    return find_tesseract() is not None


# ---------------------------------------------------------------------------
# Original tests (unchanged, except test_scanned_pdf which is updated)
# ---------------------------------------------------------------------------

def test_pdf_extraction():
    result = extract_document(DATA_FOLDER / "leave_policy_2026.pdf")
    assert result["status"] == "ok"
    assert result["file_type"] == "pdf"
    assert "Leave Policy" in result["text"]
    assert len(result["text"]) > 0


def test_docx_extraction():
    result = extract_document(DATA_FOLDER / "hr_and_it_contacts.docx")
    assert result["status"] == "ok"
    assert result["file_type"] == "docx"
    assert len(result["text"]) > 0


def test_txt_extraction():
    result = extract_document(DATA_FOLDER / "it_faq.txt")
    assert result["status"] == "ok"
    assert result["file_type"] == "txt"
    assert len(result["text"]) > 0


# UPDATED: this scanned PDF used to return "empty". Now extract_document()
# sends it to OCR automatically, so we expect real text. This is an end-to-end
# test: it uses the real OCR (PyMuPDF + Tesseract), so it is skipped if they
# are not available on the machine.
@pytest.mark.skipif(
    not ocr_is_available(),
    reason="PyMuPDF, pytesseract or Tesseract is not available",
)
def test_scanned_pdf():
    result = extract_document(
        DATA_FOLDER / "expense_claim_process_SCANNED.pdf"
    )
    assert result["status"] == "ok"
    assert result["details"]["extraction_method"] == "ocr"
    assert len(result["text"]) > 0
    assert "10,000" in result["text"]
    assert "30 days" in result["text"]
    assert "Friday" in result["text"]
    assert "finance@northwind.example" in result["text"]
    assert len(result["warnings"]) > 0       # the "may contain recognition errors" warning


def test_missing_file():
    result = extract_document(DATA_FOLDER / "missing.pdf")
    assert result["status"] == "error"
    assert result["error"] == "File not found."


def test_unsupported_file(tmp_path):
    unsupported_file = tmp_path / "example.xlsx"
    unsupported_file.write_text("sample content")
    result = extract_document(unsupported_file)
    assert result["status"] == "error"
    assert "Unsupported file type" in result["error"]


# ---------------------------------------------------------------------------
# Helpers for the OCR routing tests below
# These use MOCKING: a fake OCR replaces the real one, so the tests need
# neither Tesseract nor PyMuPDF.
# ---------------------------------------------------------------------------

def make_result(path, status, text="", error=None):
    """Build a fake extraction result with the same shape as the real ones."""
    result = extract._new_result(Path(path), "pdf")
    result["status"] = status
    result["error"] = error
    if text:
        result["parts"].append({"kind": "page", "page_number": 1, "text": text})
        result["text"] = text
    return result


@pytest.fixture
def fake_ocr(monkeypatch):
    """Replace pipeline.ocr with a fake module.

    Returns a list. Each time the fake OCR is called, the path is added to it,
    so a test can check whether OCR was (or was not) used.
    """
    calls = []

    def fake_extract_pdf_with_ocr(path):
        calls.append(Path(path))
        result = extract._new_result(Path(path), "pdf")
        result["details"]["extraction_method"] = "ocr"
        result["parts"].append({
            "kind": "page", "page_number": 1,
            "text": "Text from fake OCR", "extraction_method": "ocr",
        })
        return extract._finish_result(result)

    fake_module = types.ModuleType("pipeline.ocr")
    fake_module.extract_pdf_with_ocr = fake_extract_pdf_with_ocr
    monkeypatch.setitem(sys.modules, "pipeline.ocr", fake_module)
    return calls


@pytest.fixture
def dummy_pdf(tmp_path):
    """A file called dummy.pdf. Its content does not matter, because the tests
    that use it replace extract_pdf with a fake."""
    path = tmp_path / "dummy.pdf"
    path.write_bytes(b"not a real pdf")
    return path


@pytest.fixture
def blank_pdf(tmp_path):
    """A real PDF with one blank page and no text - behaves like a scan."""
    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(path)
    return path


# ---------------------------------------------------------------------------
# OCR routing tests: when is OCR used, and when is it not?
# ---------------------------------------------------------------------------

def test_normal_pdf_does_not_trigger_ocr(monkeypatch, fake_ocr, dummy_pdf):
    """Normal extraction says 'ok' -> return it, OCR is never called."""
    monkeypatch.setattr(
        extract, "extract_pdf",
        lambda path: make_result(path, "ok", text="Hello from a normal PDF"),
    )

    result = extract_document(dummy_pdf)

    assert result["status"] == "ok"
    assert result["text"] == "Hello from a normal PDF"
    assert "extraction_method" not in result["details"]
    assert fake_ocr == []                      # OCR was not called


def test_empty_pdf_triggers_ocr(monkeypatch, fake_ocr, dummy_pdf):
    """Normal extraction says 'empty' -> OCR is called with the same file."""
    monkeypatch.setattr(
        extract, "extract_pdf", lambda path: make_result(path, "empty")
    )

    result = extract_document(dummy_pdf)

    assert fake_ocr == [dummy_pdf]             # OCR was called exactly once
    assert result["details"]["extraction_method"] == "ocr"


def test_ocr_result_has_standard_format(monkeypatch, fake_ocr, dummy_pdf):
    """The result from OCR is passed back unchanged, in the standard shape."""
    monkeypatch.setattr(
        extract, "extract_pdf", lambda path: make_result(path, "empty")
    )

    result = extract_document(dummy_pdf)

    assert set(result) == RESULT_KEYS
    assert result["filename"] == "dummy.pdf"
    assert result["file_type"] == "pdf"
    assert result["status"] == "ok"
    assert result["text"] == "Text from fake OCR"
    assert result["parts"][0]["extraction_method"] == "ocr"


def test_pdf_error_does_not_trigger_ocr(monkeypatch, fake_ocr, dummy_pdf):
    """Normal extraction says 'error' -> keep that error, do NOT try OCR."""
    monkeypatch.setattr(
        extract, "extract_pdf",
        lambda path: make_result(path, "error", error="PdfReadError: broken file"),
    )

    result = extract_document(dummy_pdf)

    assert result["status"] == "error"
    assert result["error"] == "PdfReadError: broken file"
    assert fake_ocr == []                      # OCR was not called


def test_ocr_unavailable_gives_clean_error(monkeypatch, blank_pdf):
    """If ocr.py cannot be imported (for example PyMuPDF is not installed),
    we get an error result, not a crash."""
    monkeypatch.setitem(sys.modules, "pipeline.ocr", None)   # makes the import fail

    result = extract_document(blank_pdf)

    assert set(result) == RESULT_KEYS
    assert result["status"] == "error"
    assert "OCR is not available" in result["error"]
    assert result["warnings"]                  # the earlier warnings are kept


def test_real_empty_pdf_triggers_ocr(fake_ocr, blank_pdf):
    """No mocking of extract_pdf here: a real PDF with no text reports 'empty',
    and that real result is what sends it to OCR."""
    assert extract.extract_pdf(blank_pdf)["status"] == "empty"

    result = extract_document(blank_pdf)

    assert fake_ocr == [blank_pdf]
    assert result["text"] == "Text from fake OCR"