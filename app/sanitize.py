"""Redact PII from free text before it leaves the process."""
import re

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)")
_CARD_RE = re.compile(r"(?<!\d)\d(?:[ -]?\d){11,18}(?!\d)")


def mask_pii(text: str) -> str:
    """Redact emails, phone numbers, and long digit runs from free text."""
    text = _EMAIL_RE.sub("[EMAIL]", text)
    text = _PHONE_RE.sub("[PHONE]", text)
    text = _CARD_RE.sub("[CARD]", text)
    return text


def mask_expense(expense: dict) -> dict:
    """Return a copy of an expense dict with its description PII-masked."""
    masked = dict(expense)
    description = masked.get("description")
    if isinstance(description, str):
        masked["description"] = mask_pii(description)
    return masked
