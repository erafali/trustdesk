from pipeline.chunking import (
    split_long_text,
    create_sections,
    create_chunks
)


def test_short_text_stays_together():
    text = " ".join(["word"] * 100)

    chunks = split_long_text(text)

    assert len(chunks) == 1
    assert len(chunks[0].split()) == 100


def test_long_text_is_split():
    text = " ".join(["word"] * 1000)

    chunks = split_long_text(text)

    assert len(chunks) == 3
    assert len(chunks[0].split()) == 500
    assert len(chunks[1].split()) == 500
    assert len(chunks[2].split()) == 100


def test_overlap_is_preserved():
    text = " ".join([f"word{i}" for i in range(600)])

    chunks = split_long_text(text)

    first_words = chunks[0].split()
    second_words = chunks[1].split()

    assert first_words[-50:] == second_words[:50]


def test_empty_text():
    assert split_long_text("") == []



def test_expense_pdf_stays_in_one_section():
    document = {
        "filename": "expense_claim_process_SCANNED.pdf",
        "parts": [
            {
                "page_number": 1,
                "text": (
                    "NORTHWIND LOGISTICS - EXPENSE CLAIM PROCESS\n"
                    "1. Collect all original receipts.\n"
                    "2. Fill the expense form within 30 days.\n"
                    "3. Claims above INR 10,000 need approval.\n"
                    "4. Finance verifies claims every Friday.\n"
                    "5. Approved amounts are paid with next salary."
                )
            }
        ]
    }

    sections = create_sections(document)

    assert len(sections) == 1
    assert sections[0]["section"] == "Expense claim process"
    assert "1. Collect all original receipts." in sections[0]["text"]
    assert "5. Approved amounts are paid with next salary." in sections[0]["text"]


def test_docx_title_stays_with_subsections():
    document = {
        "filename": "laptop_and_equipment_policy.docx",
        "parts": [
            {"style": "Normal", "text": "Northwind Logistics Pvt. Ltd."},
            {"style": "Heading 1", "text": "Laptop and Equipment Policy"},
            {"style": "Heading 2", "text": "Laptops"},
            {"style": "Normal", "text": "Every employee gets a company laptop."},
            {"style": "Heading 2", "text": "Accessories"},
            {"style": "Normal", "text": "Employees can request a mouse."}
        ]
    }

    sections = create_sections(document)

    assert len(sections) == 2
    assert sections[0]["section"] == "Laptops"
    assert "Laptop and Equipment Policy" in sections[0]["text"]
    assert "Every employee gets a company laptop." in sections[0]["text"]
    assert sections[1]["section"] == "Accessories"


def test_faq_question_stays_with_answer():
    document = {
        "filename": "it_faq.txt",
        "parts": [
            {
                "text": (
                    "IT FAQ\n"
                    "Q: How do I connect to VPN?\n"
                    "A: Open GlobalConnect.\n"
                    "Q: Is software installation allowed?\n"
                    "A: Raise an IT ticket."
                )
            }
        ]
    }

    sections = create_sections(document)

    assert len(sections) == 3

    # General heading
    assert sections[0]["section"] == "General information"

    # First question and answer
    assert sections[1]["section"].startswith("Q:")
    assert "A: Open GlobalConnect." in sections[1]["text"]

    # Second question and answer
    assert sections[2]["section"].startswith("Q:")
    assert "A: Raise an IT ticket." in sections[2]["text"]


def test_pdf_page_numbers_are_preserved():
    document = {
        "filename": "sample_policy.pdf",
        "parts": [
            {
                "page_number": 1,
                "text": "1. Passwords\nUse strong passwords."
            },
            {
                "page_number": 2,
                "text": "2. VPN\nVPN is mandatory."
            }
        ]
    }

    chunks = create_chunks(document)

    assert len(chunks) == 2
    assert chunks[0]["page_numbers"] == [1]
    assert chunks[1]["page_numbers"] == [2]
