import re
from dataclasses import dataclass

from app.core.constants import EntityType

# Entities are searched only in the first part of a text to keep regex time bounded
MAX_TEXT_CHARS = 10_000


@dataclass(frozen=True)
class FoundEntity:
    entity_type: EntityType
    value: str


_EMAIL = re.compile(
    r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"
)
_URL = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
_PK_PHONE = re.compile(r"(?<![\w+])(?:\+92|0092|92|0)[\s\-]?3\d{2}[\s\-]?\d{7}(?!\d)")
_INTL_PHONE = re.compile(
    r"(?<![\w+])\+(?!92)[1-9]\d{0,2}(?:[\s\-]?\d{2,5}){2,4}(?!\d)"
)
_USERNAME = re.compile(r"(?<![\w@.])@([A-Za-z0-9_][A-Za-z0-9_.]{2,29})")

_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_MULTIPLIER = r"(?:k|m|lakh|lac|lacs|crore|hazar|hazaar|thousand|million)"
_AMOUNT_PREFIX = re.compile(
    r"(?:(?<![A-Za-z])(?:rs\.?|pkr|usd|inr|eur)|[$\u20ac\u00a3])\s?"
    + _NUMBER
    + r"(?:\s?"
    + _MULTIPLIER
    + r"\b)?",
    re.IGNORECASE,
)
_AMOUNT_SUFFIX = re.compile(
    r"(?<![\w,.])"
    + _NUMBER
    + r"(?:\s?"
    + _MULTIPLIER
    + r")?\s?(?:rs\b\.?|rupees?\b|rupay\b|rupaye\b|pkr\b|usd\b|dollars?\b|euros?\b)",
    re.IGNORECASE,
)


def _normalize_pk_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("0092"):
        digits = digits[4:]
    elif digits.startswith("92"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = digits[1:]
    return "+92" + digits


def extract_entities(text: str) -> list[FoundEntity]:
    """Find emails, URLs, phone numbers, usernames and money amounts in a text."""
    text = text[:MAX_TEXT_CHARS]
    found: dict[tuple[EntityType, str], FoundEntity] = {}

    def add(entity_type: EntityType, value: str) -> None:
        value = value.strip()
        if value:
            found.setdefault((entity_type, value.lower()), FoundEntity(entity_type, value))

    for match in _EMAIL.finditer(text):
        add(EntityType.EMAIL, match.group(0).lower())

    for match in _URL.finditer(text):
        add(EntityType.URL, match.group(0).rstrip(".,;:!?)]}'\""))

    for match in _PK_PHONE.finditer(text):
        add(EntityType.PHONE, _normalize_pk_phone(match.group(0)))

    for match in _INTL_PHONE.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if 9 <= len(digits) <= 15:
            add(EntityType.PHONE, "+" + digits)

    for match in _USERNAME.finditer(text):
        add(EntityType.USERNAME, "@" + match.group(1).rstrip("."))

    for pattern in (_AMOUNT_PREFIX, _AMOUNT_SUFFIX):
        for match in pattern.finditer(text):
            add(EntityType.AMOUNT, match.group(0).rstrip(",."))

    return list(found.values())