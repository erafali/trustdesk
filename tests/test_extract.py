
from pathlib import Path

from pipeline.extract import extract_document


# Find the project's original data folder.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FOLDER = PROJECT_ROOT / "data" / "raw"


def test_pdf_extraction():
    """Check whether a normal PDF is extracted successfully."""

    result = extract_document(DATA_FOLDER / "leave_policy_2026.pdf")

    assert result["status"] == "ok"
    assert result["file_type"] == "pdf"
    assert "Leave Policy" in result["text"]
    assert len(result["text"]) > 0


def test_docx_extraction():
    """Check whether a Word document is extracted successfully."""

    result = extract_document(DATA_FOLDER / "hr_and_it_contacts.docx")

    assert result["status"] == "ok"
    assert result["file_type"] == "docx"
    assert len(result["text"]) > 0


def test_txt_extraction():
    """Check whether a text file is extracted successfully."""

    result = extract_document(DATA_FOLDER / "it_faq.txt")

    assert result["status"] == "ok"
    assert result["file_type"] == "txt"
    assert len(result["text"]) > 0


def test_scanned_pdf():
    """A scanned PDF should be empty, not treated as an error."""

    result = extract_document(
        DATA_FOLDER / "expense_claim_process_SCANNED.pdf"
    )

    assert result["status"] == "empty"
    assert result["text"] == ""
    assert len(result["warnings"]) > 0


def test_missing_file():
    """A missing file should return an error."""

    result = extract_document(DATA_FOLDER / "missing.pdf")

    assert result["status"] == "error"
    assert result["error"] == "File not found."



def test_unsupported_file(tmp_path):
    """An existing file with an unsupported extension should return an error."""

    unsupported_file = tmp_path / "example.xlsx"
    unsupported_file.write_text("sample content")

    result = extract_document(unsupported_file)

    assert result["status"] == "error"
    assert "Unsupported file type" in result["error"]

