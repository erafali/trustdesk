"""
ocr.py - OCR for scanned PDFs (pages that are pictures, with no real text).

Job: turn each page of a scanned PDF into an image (PyMuPDF), read the image
with Tesseract (pytesseract) and return the text in the SAME result format
as extract.py.

It only ever READS files. Original files are never changed.
It does NOT clean up images, chunk text or decide which files need OCR.
"""

import io
import os
import shutil
from pathlib import Path

import pymupdf                       # PyMuPDF: opens PDFs and draws pages as images
import pytesseract                   # go-between for the Tesseract program
from PIL import Image                # Pillow: holds the page image

# Reuse the helpers from extract.py so the results look exactly the same.
from pipeline.extract import _finish_result, _new_result, _tidy_text

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

OCR_DPI = 200                        # how large to draw each page (dots per inch)
OCR_LANGUAGE = "eng"                 # English text only

# You can tell us where Tesseract is by setting this environment variable.
TESSERACT_ENV_VAR = "TESSERACT_CMD"

# Where the Windows installer normally puts Tesseract (used as a last resort).
WINDOWS_DEFAULT_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def find_tesseract():
    """Find the Tesseract program. Returns its path, or None if not found.

    We look in three places, in this order:
      1. The TESSERACT_CMD environment variable (if you set it).
      2. The PATH (this is how Linux, macOS and Docker normally find it).
      3. The usual Windows install folder.
    """
    # 1. Environment variable
    from_env = os.environ.get(TESSERACT_ENV_VAR)
    if from_env and Path(from_env).is_file():
        return from_env

    # 2. PATH
    from_path = shutil.which("tesseract")
    if from_path:
        return from_path

    # 3. Usual Windows location (on other systems this file simply won't exist)
    if Path(WINDOWS_DEFAULT_TESSERACT).is_file():
        return WINDOWS_DEFAULT_TESSERACT

    return None


def _render_page_to_image(page):
    """Draw one PDF page as a picture and return it as a Pillow image."""
    pixmap = page.get_pixmap(dpi=OCR_DPI)            # PyMuPDF draws the page
    png_bytes = pixmap.tobytes("png")                # picture data, kept in memory
    return Image.open(io.BytesIO(png_bytes))         # no temporary files on disk


# ---------------------------------------------------------------------------
# The function you call from other code
# ---------------------------------------------------------------------------

def extract_pdf_with_ocr(path):
    """Read a scanned PDF using OCR. Returns the same shape as extract.py."""
    path = Path(path)
    result = _new_result(path, "pdf")

    # Facts that mark this text as OCR-generated.
    result["details"]["extraction_method"] = "ocr"
    result["details"]["ocr_language"] = OCR_LANGUAGE
    result["details"]["ocr_dpi"] = OCR_DPI

    # Simple checks first.
    if not path.is_file():
        result["status"] = "error"
        result["error"] = "File not found."
        return result
    if path.suffix.lower() != ".pdf":
        result["status"] = "error"
        result["error"] = f"OCR only supports PDF files, not '{path.suffix}'."
        return result

    try:
        # Tell pytesseract where the Tesseract program is.
        tesseract_path = find_tesseract()
        if tesseract_path is None:
            result["status"] = "error"
            result["error"] = (
                "Tesseract was not found. Install it, add it to your PATH, "
                f"or set the {TESSERACT_ENV_VAR} environment variable."
            )
            return result
        pytesseract.pytesseract.tesseract_cmd = tesseract_path
        result["details"]["tesseract_version"] = str(
            pytesseract.get_tesseract_version()
        )

        # Open the PDF (read only) and OCR it page by page.
        with pymupdf.open(path) as document:
            if document.needs_pass and not document.authenticate(""):
                raise ValueError("PDF is password-protected.")

            result["details"]["page_count"] = document.page_count

            for number, page in enumerate(document, start=1):   # pages start at 1
                image = _render_page_to_image(page)
                raw_text = pytesseract.image_to_string(image, lang=OCR_LANGUAGE)
                text = _tidy_text(raw_text)                      # same tidy as extract.py

                if not text:
                    result["warnings"].append(f"OCR found no text on page {number}.")
                result["parts"].append({
                    "kind": "page",
                    "page_number": number,
                    "text": text,
                    "extraction_method": "ocr",
                })

        result["warnings"].append(
            "Text came from OCR and may contain recognition errors."
        )
    except pytesseract.TesseractNotFoundError:
        result["status"] = "error"
        result["error"] = "Tesseract could not be run. Check the installation."
    except Exception as error:                          # never crash the pipeline
        result["status"] = "error"
        result["error"] = f"{type(error).__name__}: {error}"
    return _finish_result(result)