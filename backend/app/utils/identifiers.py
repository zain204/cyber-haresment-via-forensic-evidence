import secrets
from datetime import datetime, timezone


def generate_number(prefix: str) -> str:
    """Return a readable ID such as CASE-2026-A1B2C3."""
    year = datetime.now(timezone.utc).year
    return f"{prefix}-{year}-{secrets.token_hex(3).upper()}"


def generate_case_number() -> str:
    return generate_number("CASE")


def generate_evidence_number() -> str:
    return generate_number("EVD")


def generate_report_number() -> str:
    return generate_number("RPT")