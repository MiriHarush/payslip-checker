"""Extract plain text from a payslip PDF, in logical (reading) order.

Usage (inside the backend container):
    python -m extract data/synthetic/payslip_001.pdf
"""

import sys
from pathlib import Path
from typing import IO

import pdfplumber
from bidi.algorithm import get_display

# Words that appear on almost every Hebrew payslip
PAYSLIP_WORDS = ["שכר", "תלוש", "ניכויים", "ברוטו", "נטו", "מס"]


def is_visual_order(text: str) -> bool:
    """Return True if the Hebrew in `text` is reversed (visual order).

    Some PDFs store glyphs in drawing order, so "שכר" comes out as "רכש".
    Count how many PAYSLIP_WORDS appear as-is vs. reversed, and decide.

    Examples:
        is_visual_order("רכש שולת")  -> True   (reversed)
        is_visual_order("תלוש שכר")  -> False  (already readable)
        is_visual_order("hello 123") -> False  (no Hebrew words found)
    """
    readable_count=0
    reversed_count=0

    for word in PAYSLIP_WORDS:
        if word in text:
            readable_count+=1
        if word[::-1] in text:
            reversed_count+=1
    return reversed_count > readable_count

    """"   
    readable = sum(word in text for word in PAYSLIP_WORDS)
    reversed_ = sum(word[::-1] in text for word in PAYSLIP_WORDS)
    return reversed_ > readable
    """
def extract_text(source: str | Path | IO[bytes]) -> str:
    """Return the PDF's text, one printed line per text line.

    If the text comes out in visual order (e.g. "םירוצ ןיע ,112 רחשה"),
    run the Unicode bidi algorithm on each line to restore logical order
    ("השחר 112, עין צורים"). Text that is already logical is left as-is.
    """
    with pdfplumber.open(source) as pdf:
        lines = [
            line
            for page in pdf.pages
            for line in (page.extract_text() or "").splitlines()
        ]

    if is_visual_order("\n".join(lines)):
        lines = [get_display(line) for line in lines]
    return "\n".join(lines)


if __name__ == "__main__":
    print(extract_text(sys.argv[1]))
