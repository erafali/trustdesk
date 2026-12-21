"""
tests/test_cleaning.py - tests for pipeline/cleaning.py

Run from the project root with:
    python -m pytest tests/test_cleaning.py -v
"""

from pathlib import Path

import pytest

from pipeline.cleaning import (
    clean_text,
    limit_blank_lines,
    normalize_line_endings,
    normalize_spaces,
    remove_control_characters,
)
from pipeline.extract import extract_document

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FOLDER = PROJECT_ROOT / "data" / "raw"


# ---------------------------------------------------------------------------
# Normal text
# ---------------------------------------------------------------------------

def test_normal_text_is_unchanged():
    text = (
        "Leave Policy (Version 4.0)\n"
        "\n"
        "1. Annual leave\n"
        "All full-time employees are entitled to 21 days of paid annual leave."
    )
    assert clean_text(text) == text


def test_cleaning_twice_gives_the_same_result():
    messy = "  Hello \t\t world \r\n\r\n\r\n\r\nSecond\x00 paragraph  "
    once = clean_text(messy)
    assert clean_text(once) == once


def test_words_and_case_are_not_changed():
    assert clean_text("  THE Quick   brown  Fox ") == "THE Quick brown Fox"


# ---------------------------------------------------------------------------
# Line endings
# ---------------------------------------------------------------------------

def test_line_endings_become_newlines():
    assert normalize_line_endings("a\r\nb\rc\nd") == "a\nb\nc\nd"


def test_form_feed_and_vertical_tab_become_line_breaks():
    # A page break must not glue two words together.
    assert clean_text("end of page one.\x0cstart of page two.") == (
        "end of page one.\nstart of page two."
    )
    assert clean_text("first\x0bsecond") == "first\nsecond"


# ---------------------------------------------------------------------------
# Spaces and tabs
# ---------------------------------------------------------------------------

def test_excessive_spaces_are_collapsed():
    assert clean_text("Claims   above     INR 10,000") == "Claims above INR 10,000"


def test_spaces_at_line_start_and_end_are_removed():
    assert clean_text("   first line   \n   second line  ") == "first line\nsecond line"


def test_tabs_become_single_spaces():
    assert clean_text("Name\t\tValue") == "Name Value"
    assert clean_text("\t• Item one") == "• Item one"


def test_non_breaking_space_becomes_normal_space():
    # The words must stay separate, and the amount must stay intact.
    assert clean_text("INR\u00a010,000") == "INR 10,000"


def test_normalize_spaces_keeps_line_structure():
    assert normalize_spaces("a  b\n c \t d") == "a b\nc d"


# ---------------------------------------------------------------------------
# Blank lines
# ---------------------------------------------------------------------------

def test_many_blank_lines_become_one():
    assert clean_text("First paragraph.\n\n\n\n\nSecond paragraph.") == (
        "First paragraph.\n\nSecond paragraph."
    )


def test_paragraph_separation_is_kept():
    assert clean_text("Paragraph one.\n\nParagraph two.") == "Paragraph one.\n\nParagraph two."


def test_single_newlines_are_not_turned_into_blank_lines():
    assert clean_text("Line one\nLine two\nLine three") == "Line one\nLine two\nLine three"


def test_lines_with_only_spaces_count_as_blank_lines():
    assert clean_text("One\n   \n\t\n   \nTwo") == "One\n\nTwo"


def test_blank_lines_at_start_and_end_are_removed():
    assert clean_text("\n\n\nText\n\n\n") == "Text"


def test_limit_blank_lines_directly():
    assert limit_blank_lines("a\n\n\n\nb") == "a\n\nb"


# ---------------------------------------------------------------------------
# Control characters and invisible characters
# ---------------------------------------------------------------------------

def test_control_characters_are_removed():
    # \x00 null, \x07 bell, \x1b escape, \x7f delete
    assert clean_text("Hel\x00lo\x07 Wor\x1bld\x7f!") == "Hello World!"


def test_remove_control_characters_keeps_newline_and_tab():
    assert remove_control_characters("a\nb\tc\x00") == "a\nb\tc"


def test_invisible_characters_are_removed():
    assert clean_text("pass\u00adword") == "password"           # soft hyphen
    assert clean_text("approv\u200bed") == "approved"            # zero-width space
    assert clean_text("\ufeffLeave Policy") == "Leave Policy"    # byte-order mark


def test_zero_width_joiner_is_kept():
    # Needed by some scripts and emoji, so we do not remove it.
    assert clean_text("a\u200db") == "a\u200db"


# ---------------------------------------------------------------------------
# Empty text and None
# ---------------------------------------------------------------------------

def test_none_gives_empty_string():
    assert clean_text(None) == ""


def test_empty_and_whitespace_only_text_give_empty_string():
    assert clean_text("") == ""
    assert clean_text("   \n\t\n   ") == ""
    assert clean_text("\x00\x07\u200b") == ""


def test_non_text_input_raises_a_clear_error():
    with pytest.raises(TypeError):
        clean_text(123)


# ---------------------------------------------------------------------------
# Important information must be preserved
# ---------------------------------------------------------------------------

def test_important_policy_information_is_preserved():
    text = (
        "Leave Policy (Version 4.0)\n"
        "1. Annual leave\n"
        "- 21 days of paid annual leave, credited at 1.75 days per month.\n"
        "• Up to 10 unused days can be carried forward; they expire on 31 March.\n"
        "Claims above INR 10,000 need approval. Hotel limit: ₹5,000 (metro).\n"
        "Contact finance@northwind.example or call ext 2200.\n"
        "Holiday: Republic Day - 26 January 2026 (2026-01-26, 26/01/2026).\n"
        "Employee NW-20431, phone +91-99100-22113.\n"
        "Header: X-Gateway-Key; key (device_id, seq); 50% done.\n"
        "Install path: C:\\Program Files\\Tesseract-OCR\\tesseract.exe\n"
        "“Quoted” text — with a dash and an apostrophe: it’s fine.\n"
    )
    cleaned = clean_text(text)

    for must_keep in [
        "Leave Policy (Version 4.0)", "1. Annual leave", "- 21 days", "• Up to 10",
        "1.75 days per month", "31 March", "INR 10,000", "₹5,000",
        "finance@northwind.example", "ext 2200", "26 January 2026", "2026-01-26",
        "26/01/2026", "NW-20431", "+91-99100-22113", "X-Gateway-Key",
        "(device_id, seq)", "50%", "C:\\Program Files\\Tesseract-OCR\\tesseract.exe",
        "“Quoted” text — with a dash and an apostrophe: it’s fine.",
    ]:
        assert must_keep in cleaned


def test_required_low_confidence_sentence_is_preserved():
    sentence = "I'm not sure about this — I've raised a ticket for the HR/IT team"
    assert clean_text(f"  {sentence}  ") == sentence


def test_headings_and_bullets_stay_on_their_own_lines():
    text = "2. Sick leave\n- Eight days\n- Certificate after 3 days"
    assert clean_text(text) == text


# ---------------------------------------------------------------------------
# Real extracted text (skipped if the data folder is not there)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not (DATA_FOLDER / "leave_policy_2026.pdf").exists(),
    reason="data/raw/leave_policy_2026.pdf not found",
)
def test_cleaning_real_extracted_pdf_keeps_the_content():
    raw = extract_document(DATA_FOLDER / "leave_policy_2026.pdf")["text"]
    cleaned = clean_text(raw)

    assert "21 days of paid annual leave" in cleaned
    assert "1 January 2026" in cleaned
    assert "\t" not in cleaned
    assert "  " not in cleaned
    assert "\n\n\n" not in cleaned
    assert raw.split() == cleaned.split()        # exactly the same words, in order