"""Find and hide PII (names, ID numbers, addresses, bank details) in payslip text.

Runs locally, before any text is sent to the LLM.

    redacted_text, mapping = redact(text)

`redacted_text` has PII replaced by placeholders like [NAME_1] or [ID_1].
`mapping` maps each placeholder back to the original value; it never leaves
our server, so answers from the LLM can be shown with the real values.

Two layers, so a different payslip layout is still covered:
1. Labels: a line like "שם העובד: שרה כהן" -> the value after the label is PII.
2. Patterns: any 9-digit number that passes the ID check digit is an ID,
   wherever it appears.
"""

import re

# Labels whose value (the rest of the line) is PII, grouped by placeholder kind.
# Several spellings per kind, since payslip layouts differ.
PII_LABELS = {
    "NAME": ["שם העובד", "שם העובדת", "שם עובד", "שם"],
    "ID": ["מספר זהות", "תעודת זהות", "ת.ז.", "ת\"ז"],
    "EMPLOYER": ["שם המעסיק", "שם מעסיק", "מעסיק"],
    "COMPANY_ID": ["ח.פ.", "ח\"פ", "מספר תיק ניכויים"],
    "ADDRESS": ["כתובת"],
    "BANK": ["חשבון בנק", "פרטי בנק"],
    "EMPLOYEE_NUMBER": ["מספר עובד"],
}

# Text values that may repeat elsewhere in the document (e.g. a name in a
# footer) - after finding them by label, we hide every other occurrence too.
REPEATING_PREFIXES = ("[NAME_", "[EMPLOYER_", "[ADDRESS_")

# 9 digits in a row, not part of a longer number
NINE_DIGITS = re.compile(r"(?<!\d)\d{9}(?!\d)")

# Israeli phone numbers: 050-1234567, 03-6123456, +972-52-123-4567 (dashes/spaces optional)
PHONE = re.compile(r"(?<!\d)(?:\+972[-\s]?|0)(?:[23489]|5\d|7\d)[-\s]?\d{3}[-\s]?\d{4}(?!\d)")

# Email addresses: name@example.co.il
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def is_valid_israeli_id(id_number: str) -> bool:
    """Return True if `id_number` is a 9-digit Israeli ID with a valid check digit.

    Multiply the digits by 1, 2, 1, 2, ... (all 9 of them, including the
    check digit). If a product is above 9, subtract 9. For a valid ID the
    sum is a multiple of 10.

    Examples:
        is_valid_israeli_id("123456782") -> True
        is_valid_israeli_id("123456789") -> False  (wrong check digit)
        is_valid_israeli_id("12345678")  -> False  (only 8 digits)
        is_valid_israeli_id("12345678a") -> False  (not all digits)
    """

    if len(id_number) != 9 or not id_number.isdigit():
        return False
    
    total = 0
    for i, char in enumerate(id_number):
        digit = int(char)
        product = digit * (1 if i % 2 == 0 else 2)
        if product > 9:
            product -= 9
        total += product
        
    return total % 10 == 0


def get_placeholder(mapping: dict[str, str], kind: str, value: str) -> str:
    """Return the placeholder for `value`, creating a new one if needed.

    The same value always gets the same placeholder, so the LLM can tell
    that two mentions are the same person.

        get_placeholder({}, "NAME", "שרה כהן")  -> "[NAME_1]"
    """
    # Seen this value before? Reuse its placeholder
    for placeholder, original in mapping.items():
        
        if original == value:
            
            return placeholder

    # New value: count existing placeholders of this kind to pick the number
    count = 0
    for placeholder in mapping:
        if placeholder.startswith(f"[{kind}_"):
            count += 1

    placeholder = f"[{kind}_{count + 1}]"
    mapping[placeholder] = value
    return placeholder


def redact_line(line: str, mapping: dict[str, str]) -> str:
    """Hide the value of one "label: value" line, if the label is a PII label.

        redact_line("שם העובד: שרה כהן", {})  -> "שם העובד: [NAME_1]"
        redact_line("ברוטו: 17,944.48", {})    -> "ברוטו: 17,944.48"  (not PII)
    """
    if ":" not in line:
        return line

    label, value = line.split(":", 1)
    label = label.strip()
    value = value.strip()

    for kind, labels in PII_LABELS.items():
        if label in labels:
            return f"{label}: {get_placeholder(mapping, kind, value)}"
    return line


def redact_labeled_lines(text: str, mapping: dict[str, str]) -> str:
    """Layer 1: hide the value after every known PII label."""
    lines = []
    for line in text.splitlines():
        lines.append(redact_line(line, mapping))
    text = "\n".join(lines)

    # A name or address may appear again without a label (e.g. a signature line)
    for placeholder, value in mapping.items():
        if placeholder.startswith(REPEATING_PREFIXES):
            text = text.replace(value, placeholder)
    return text


def redact_ids(text: str, mapping: dict[str, str]) -> str:
    """Layer 2: hide every valid Israeli ID number, wherever it appears.

        redact_ids("העובד 123456782 עבר", {})  -> "העובד [ID_1] עבר"
        redact_ids("סכום 123456789", {})        -> "סכום 123456789"  (not a valid ID)
    """
    for match in NINE_DIGITS.finditer(text):
        number = match.group()
        if is_valid_israeli_id(number):
            text = text.replace(number, get_placeholder(mapping, "ID", number))
    return text


def redact_contacts(text: str, mapping: dict[str, str]) -> str:
    """Layer 3: hide phone numbers and email addresses, wherever they appear.

    Mostly for free-text chat questions ("you can reach me at 050-1234567").

        redact_contacts("טלפון 050-1234567", {})       -> "טלפון [PHONE_1]"
        redact_contacts("מייל dana@example.com", {})  -> "מייל [EMAIL_1]"
    """
    #def redact_contacts(text: str, mapping: dict[str, str]) -> str:
    """...התיעוד נשאר..."""
    for pattern, kind in [(PHONE, "PHONE"), (EMAIL, "EMAIL")]:
        for match in pattern.finditer(text):
            value = match.group()
            text = text.replace(value, get_placeholder(mapping, kind, value))
    return text


def redact(text: str) -> tuple[str, dict[str, str]]:
    """Hide all PII in `text`. Returns (redacted_text, placeholder -> original)."""
    mapping: dict[str, str] = {}
    text = redact_labeled_lines(text, mapping)
    text = redact_ids(text, mapping)
    text = redact_contacts(text, mapping)
    return text, mapping


def restore(text: str, mapping: dict[str, str]) -> str:
    """Put the original values back (e.g. in an LLM answer shown to the user)."""
    for placeholder, original in mapping.items():
        text = text.replace(placeholder, original)
    return text
