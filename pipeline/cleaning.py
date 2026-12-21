"""
cleaning.py - Step 2 of the TrustDesk data pipeline.

Job: take extracted text and tidy it up so later steps get consistent text.
It fixes the "shape" of the text (spaces, tabs, blank lines, hidden characters).
It does NOT change any words, numbers, punctuation or meaning, and it does not
rewrite, join or reorder sentences.
"""

import re
import unicodedata

# Characters that are invisible but can sit inside words and break searching.
#   \u200b  zero-width space       \u00ad  soft hyphen (a hidden hyphenation hint)
#   \ufeff  byte-order mark (BOM)  \u2060  word joiner
INVISIBLE_CHARACTERS = {"\u200b", "\u00ad", "\ufeff", "\u2060"}

# Other characters that mean "start a new line".
#   \r  old Mac / half of a Windows line ending   \x0b  vertical tab
#   \x0c  form feed (a page break)                \x85  "next line"
#   \u2028 / \u2029  Unicode line and paragraph separators
OTHER_LINE_BREAKS = ("\r", "\x0b", "\x0c", "\x85", "\u2028", "\u2029")


def normalize_line_endings(text):
    """Make every kind of line break a plain "\\n"."""
    text = text.replace("\r\n", "\n")            # Windows line ending first
    for line_break in OTHER_LINE_BREAKS:
        text = text.replace(line_break, "\n")
    return text


def remove_control_characters(text):
    """Remove hidden characters, but keep newlines and tabs.

    Control characters (like the null character or the "bell") are never part
    of real text. Tabs are kept here because they separate words; the next step
    turns them into spaces.
    """
    kept = []
    for char in text:
        if char in INVISIBLE_CHARACTERS:
            continue                              # drop invisible characters
        if unicodedata.category(char) == "Cc" and char not in ("\n", "\t"):
            continue                              # drop control characters
        kept.append(char)
    return "".join(kept)


def normalize_spaces(text):
    """Fix spaces on every line.

    For each line: tabs and unusual spaces (like the non-breaking space) become
    normal spaces, repeated spaces become one, and spaces at the start and end
    of the line are removed.
    """
    lines = text.split("\n")
    # line.split() cuts a line into words at ANY whitespace (spaces, tabs,
    # non-breaking spaces...). " ".join(...) puts the words back with one space.
    return "\n".join(" ".join(line.split()) for line in lines)


def limit_blank_lines(text):
    """Allow at most ONE blank line in a row (a blank line separates paragraphs)."""
    return re.sub(r"\n{3,}", "\n\n", text)       # 3+ newlines in a row -> 2


def clean_text(text):
    """Clean extracted text and return the cleaned text.

    - None or empty text gives "" (an empty string).
    - Anything that is not text (for example a number) raises a TypeError,
      because that would be a bug in our code, not a problem in a document.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        raise TypeError(f"clean_text expects a string or None, got {type(text).__name__}")

    text = normalize_line_endings(text)           # 1. one kind of line break
    text = remove_control_characters(text)        # 2. remove hidden characters
    text = normalize_spaces(text)                 # 3. tidy spaces and tabs
    text = limit_blank_lines(text)                # 4. at most one blank line
    return text.strip()                           # 5. trim the whole text