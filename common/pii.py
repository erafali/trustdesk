
import re


# Official Northwind email addresses that should not be masked.
OFFICIAL_EMAILS = {
    "hr@northwind.example",
    "it@northwind.example",
    "payroll@northwind.example",
    "security@northwind.example",
    "ethics@northwind.example",
    "finance@northwind.example",
}


def mask_emails(text):
    """Mask email addresses except approved official addresses."""

    def replace_email(match):
        email = match.group(0)

        if email.lower() in OFFICIAL_EMAILS:
            return email

        return "[EMAIL]"

    pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"

    return re.sub(pattern, replace_email, text)


def mask_phone_numbers(text):
    """Mask Indian mobile numbers."""

    
    pattern = (
        r"(?<!\d)"
        r"(?:\+91[-\s]?)?"
        r"[6-9]\d{4}[-\s]?\d{5}"
        r"(?!\d)"
    )


    return re.sub(pattern, "[PHONE]", text)


def mask_employee_ids(text):
    """Mask Northwind employee IDs."""

    pattern = r"\bNW-\d{5}\b"

    return re.sub(pattern, "[EMPLOYEE_ID]", text, flags=re.IGNORECASE)


def mask_pii(text):
    """Mask personal information from text."""

    if text is None:
        return ""

    if not isinstance(text, str):
        raise TypeError("PII masking expects text input.")

    text = mask_emails(text)
    text = mask_phone_numbers(text)
    text = mask_employee_ids(text)

    return text
