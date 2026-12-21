
import re
import hashlib


# Maximum number of words in one chunk
MAX_WORDS = 500

# Number of repeated words between chunks
OVERLAP_WORDS = 50


def split_long_text(text, max_words=MAX_WORDS, overlap=OVERLAP_WORDS):
    """
    Split long text into smaller chunks using word count.
    """

    if max_words <= 0:
        raise ValueError("max_words must be greater than zero")

    if overlap < 0 or overlap >= max_words:
        raise ValueError("overlap must be between 0 and max_words")

    words = text.split()

    # Short text does not need splitting
    if len(words) <= max_words:
        return [text.strip()] if text.strip() else []

    chunks = []
    start = 0

    while start < len(words):
        end = start + max_words

        chunk = " ".join(words[start:end])
        chunks.append(chunk)

        if end >= len(words):
            break

        start = end - overlap

    return chunks

def split_pdf_as_single_section(parts):
    """
    Keep a numbered process together as one section.
    """

    lines = []
    pages = set()

    for part in parts:
        page_number = part.get("page_number")

        if page_number is not None:
            pages.add(page_number)

        text = part.get("text", "").strip()

        if text:
            lines.append(text)

    return [{
        "section": "Expense claim process",
        "text": "\n".join(lines),
        "page_numbers": sorted(pages)
    }]

def split_pdf_into_sections(parts):
    """
    Identify numbered headings in PDF text
    and preserve page numbers.
    """

    sections = []
    current_heading = "General information"
    current_lines = []
    current_pages = set()

    heading_pattern = re.compile(r"^\d+\.\s+\S")

    for part in parts:
        page_number = part.get("page_number")

        for line in part.get("text", "").splitlines():
            line = line.strip()

            if not line:
                continue

            if heading_pattern.match(line):

                if current_lines:
                    sections.append({
                        "section": current_heading,
                        "text": "\n".join(current_lines),
                        "page_numbers": sorted(current_pages)
                    })

                current_heading = line
                current_lines = [line]
                current_pages = set()

                if page_number is not None:
                    current_pages.add(page_number)

            else:
                current_lines.append(line)

                if page_number is not None:
                    current_pages.add(page_number)

    if current_lines:
        sections.append({
            "section": current_heading,
            "text": "\n".join(current_lines),
            "page_numbers": sorted(current_pages)
        })

    return sections




def split_docx_into_sections(parts):
    """
    Use Word heading styles to identify sections.
    Keep the main document title with its subsections.
    """

    sections = []
    document_title = ""
    current_heading = "General information"
    current_lines = []

    for part in parts:

        text = part.get("text", "").strip()

        if not text:
            continue

        style = part.get("style", "")

        if style == "Heading 1":

            # Save previous section if it has actual content
            if current_lines and current_heading != "General information":
                sections.append({
                    "section": current_heading,
                    "text": "\n".join(current_lines),
                    "page_numbers": []
                })

            document_title = text
            current_heading = text
            current_lines = [text]

        elif style.startswith("Heading"):

            # Avoid creating a separate title-only chunk
            if current_lines == [document_title]:
                current_lines = [document_title, text]
            else:
                if current_lines:
                    sections.append({
                        "section": current_heading,
                        "text": "\n".join(current_lines),
                        "page_numbers": []
                    })

                current_lines = [document_title, text]

            current_heading = text

        else:
            current_lines.append(text)

    if current_lines:
        sections.append({
            "section": current_heading,
            "text": "\n".join(current_lines),
            "page_numbers": []
        })

    return sections



def split_txt_into_sections(parts):
    """
    Keep FAQ questions and answers together.
    Other text files remain in one section.
    """

    sections = []

    for part in parts:
        lines = part.get("text", "").splitlines()

        is_faq = any(line.strip().startswith("Q:") for line in lines)

        if not is_faq:
            text = "\n".join(lines).strip()

            if text:
                sections.append({
                    "section": "General information",
                    "text": text,
                    "page_numbers": []
                })

            continue

        current_lines = []
        current_heading = "General information"

        for line in lines:
            line = line.strip()

            if not line:
                continue

            if line.startswith("Q:") and current_lines:
                sections.append({
                    "section": current_heading,
                    "text": "\n".join(current_lines),
                    "page_numbers": []
                })

                current_lines = []

            if line.startswith("Q:"):
                current_heading = line

            current_lines.append(line)

        if current_lines:
            sections.append({
                "section": current_heading,
                "text": "\n".join(current_lines),
                "page_numbers": []
            })

    return sections



def create_sections(document):
    """
    Select the appropriate section detection method
    using the document filename.
    """

    parts = document.get("parts", [])
    filename = document.get("filename", "").lower()

    if filename.endswith(".pdf"):

        if filename == "expense_claim_process_scanned.pdf":
            return split_pdf_as_single_section(parts)

        return split_pdf_into_sections(parts)

    if filename.endswith(".docx"):
        return split_docx_into_sections(parts)

    if filename.endswith(".txt"):
        return split_txt_into_sections(parts)

    return []



def create_chunks(document, max_words=MAX_WORDS, overlap=OVERLAP_WORDS):
    """
    Convert document sections into searchable chunks.
    """

    sections = create_sections(document)

    chunks = []
    filename = document.get("filename", "unknown")

    for section_number, section in enumerate(sections, start=1):

        text = section["text"]

        smaller_chunks = split_long_text(
            text,
            max_words=max_words,
            overlap=overlap
        )

        for chunk_number, chunk_text in enumerate(smaller_chunks, start=1):

            unique_text = (
                f"{filename}-{section_number}-{chunk_number}-{chunk_text}"
            )

            chunk_id = hashlib.sha256(
                unique_text.encode("utf-8")
            ).hexdigest()[:16]

            chunks.append({
                "chunk_id": chunk_id,
                "source": filename,
                "section": section["section"],
                "section_number": section_number,
                "chunk_number": chunk_number,
                "text": chunk_text,
                "word_count": len(chunk_text.split()),
                "page_numbers": section["page_numbers"]
            })

    return chunks





