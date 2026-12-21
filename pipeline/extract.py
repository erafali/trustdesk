"""
extract.py - Step 1 of the TrustDesk data pipeline.

Job: read PDF, DOCX and TXT files and return their text plus basic metadata.
If a PDF has no text at all (a scan), extract_document() hands it to ocr.py.
It does NOT clean, chunk or read CSV files - those are separate steps.
It only ever READS files. Original files are never changed.
"""

from pathlib import Path

from docx import Document                      # python-docx: reads Word files
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader                    # pypdf: reads PDF files

# File types this module can read (lowercase, with the dot).
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


# ---------------------------------------------------------------------------
# Small helper functions
# ---------------------------------------------------------------------------

def _tidy_text(text):
    """Make line endings consistent and trim empty space around the text."""
    text = text.replace("\x00", "")                       # remove null characters
    text = text.replace("\r\n", "\n").replace("\r", "\n")  # Windows/Mac -> "\n"
    lines = [line.rstrip() for line in text.split("\n")]   # trim spaces at line ends
    return "\n".join(lines).strip()


def _new_result(path, file_type):
    """Create an empty result dictionary. Every extractor fills this in."""
    return {
        "filename": path.name,        # e.g. "leave_policy_2026.pdf"
        "file_type": file_type,       # "pdf", "docx" or "txt"
        "source_path": str(path),     # the path we were given
        "status": "ok",               # "ok", "empty" or "error"
        "error": None,                # error message if something went wrong
        "warnings": [],               # small problems that did not stop us
        "details": {},                # extra facts (page count, encoding, ...)
        "parts": [],                  # the text, in pieces (pages, paragraphs...)
        "text": "",                   # all the text joined together
    }


def _finish_result(result):
    """Join all the parts into one text and mark the file 'empty' if no text."""
    texts = [part["text"] for part in result["parts"] if part["text"]]
    result["text"] = "\n\n".join(texts)
    if result["status"] == "ok" and not result["text"]:
        result["status"] = "empty"
        result["warnings"].append("No text found in this file.")
    return result


def _table_to_text(table):
    """Turn a Word table into text: one line per row, cells joined with ' | '."""
    lines = []
    for row in table.rows:
        cells = [_tidy_text(cell.text) for cell in row.cells]
        if any(cells):                                    # skip fully blank rows
            lines.append(" | ".join(cells))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# One extractor per file type
# ---------------------------------------------------------------------------

def extract_pdf(path):
    """Read a PDF page by page. Each page becomes one 'part'."""
    path = Path(path)
    result = _new_result(path, "pdf")
    try:
        reader = PdfReader(path)

        if reader.is_encrypted:                           # locked PDF?
            if reader.decrypt("") == 0:                   # try an empty password
                raise ValueError("PDF is password-protected.")

        result["details"]["page_count"] = len(reader.pages)

        for number, page in enumerate(reader.pages, start=1):   # pages start at 1
            text = _tidy_text(page.extract_text() or "")
            if not text:
                result["warnings"].append(
                    f"Page {number} has no extractable text (it may be scanned)."
                )
            result["parts"].append(
                {"kind": "page", "page_number": number, "text": text}
            )
    except Exception as error:                            # never crash the pipeline
        result["status"] = "error"
        result["error"] = f"{type(error).__name__}: {error}"
    return _finish_result(result)


def extract_docx(path):
    """Read a Word file. Paragraphs and tables are kept in document order."""
    path = Path(path)
    result = _new_result(path, "docx")
    try:
        document = Document(path)
        paragraph_count = 0
        table_count = 0

        # iter_inner_content() gives paragraphs and tables in the order
        # they appear in the document.
        for item in document.iter_inner_content():
            if isinstance(item, Paragraph):
                text = _tidy_text(item.text)
                if text:                                  # skip blank paragraphs
                    paragraph_count += 1
                    result["parts"].append(
                        {"kind": "paragraph", "style": item.style.name, "text": text}
                    )
            elif isinstance(item, Table):
                text = _table_to_text(item)
                if text:
                    table_count += 1
                    result["parts"].append(
                        {"kind": "table", "style": None, "text": text}
                    )

        result["details"]["paragraph_count"] = paragraph_count
        result["details"]["table_count"] = table_count
    except Exception as error:
        result["status"] = "error"
        result["error"] = f"{type(error).__name__}: {error}"
    return _finish_result(result)


def extract_txt(path):
    """Read a text file as UTF-8, with fallbacks if the encoding is different."""
    path = Path(path)
    result = _new_result(path, "txt")
    try:
        raw_bytes = path.read_bytes()                     # read only, never write

        # Try encodings in order. 'utf-8-sig' also handles the hidden marker
        # (BOM) that Windows Notepad sometimes adds. 'cp1252' is the usual
        # Windows encoding.
        text = None
        for encoding in ("utf-8-sig", "cp1252"):
            try:
                text = raw_bytes.decode(encoding)
                result["details"]["encoding"] = encoding
                break
            except UnicodeDecodeError:
                continue

        if text is None:                                  # last resort
            text = raw_bytes.decode("utf-8", errors="replace")
            result["details"]["encoding"] = "utf-8 (with replaced characters)"
            result["warnings"].append("Some characters could not be decoded.")
        elif result["details"]["encoding"] == "cp1252":
            result["warnings"].append("File is not UTF-8; read as cp1252.")

        result["parts"].append({"kind": "text", "text": _tidy_text(text)})
    except Exception as error:
        result["status"] = "error"
        result["error"] = f"{type(error).__name__}: {error}"
    return _finish_result(result)


# ---------------------------------------------------------------------------
# Functions you call from other code
# ---------------------------------------------------------------------------

def extract_document(path):
    """Pick the right extractor from the file extension and run it."""
    path = Path(path)
    extension = path.suffix.lower()

    if not path.is_file():
        result = _new_result(path, extension.lstrip(".") or "unknown")
        result["status"] = "error"
        result["error"] = "File not found."
        return result

    if extension == ".pdf":
        result = extract_pdf(path)

        if result["status"] != "empty":
            return result

        try:
            from pipeline.ocr import extract_pdf_with_ocr
        except ImportError as error:
            result["status"] = "error"
            result["error"] = f"OCR is not available: {error}"
            return result

        return extract_pdf_with_ocr(path)

    if extension == ".docx":
        return extract_docx(path)
    if extension == ".txt":
        return extract_txt(path)

    result = _new_result(path, extension.lstrip(".") or "unknown")
    result["status"] = "error"
    result["error"] = f"Unsupported file type '{extension}'."
    return result


def extract_folder(folder):
    """Extract every supported file (.pdf, .docx, .txt) in a folder.

    Other files (for example the CSV) are skipped. Results come back sorted
    by filename so the order is always the same.
    """
    folder = Path(folder)
    results = []
    for path in sorted(folder.iterdir()):
        if path.name.startswith("~$"):                    # Word's temporary lock files
            continue
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            results.append(extract_document(path))
    return results