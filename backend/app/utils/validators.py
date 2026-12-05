import re
from pathlib import PurePosixPath

from app.core.constants import EvidenceType

MAX_PASSWORD_BYTES = 72  # bcrypt limit


def validate_password_strength(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password must be at most 72 bytes long")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("Password must contain at least one letter and one digit")
    return password


# extension -> (evidence type, MIME type decided by the server, not the client)
ALLOWED_EVIDENCE_FILES: dict[str, tuple[EvidenceType, str]] = {
    ".png": (EvidenceType.SCREENSHOT, "image/png"),
    ".jpg": (EvidenceType.SCREENSHOT, "image/jpeg"),
    ".jpeg": (EvidenceType.SCREENSHOT, "image/jpeg"),
    ".webp": (EvidenceType.SCREENSHOT, "image/webp"),
    ".eml": (EvidenceType.EMAIL, "message/rfc822"),
    ".txt": (EvidenceType.CHAT_EXPORT, "text/plain"),
    ".zip": (EvidenceType.CHAT_EXPORT, "application/zip"),
    ".pdf": (EvidenceType.PDF, "application/pdf"),
}


def _matches_signature(extension: str, data: bytes) -> bool:
    """Check the real file content (magic bytes) against the claimed extension."""
    if extension == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if extension in (".jpg", ".jpeg"):
        return data.startswith(b"\xff\xd8\xff")
    if extension == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if extension == ".pdf":
        return data.startswith(b"%PDF-")
    if extension == ".zip":
        return data.startswith(b"PK\x03\x04")
    if extension in (".txt", ".eml"):
        return b"\x00" not in data[:8192]
    return False


def validate_evidence_file(filename: str, data: bytes) -> tuple[EvidenceType, str]:
    """Return (evidence type, MIME type) or raise ValueError."""
    if not data:
        raise ValueError("The uploaded file is empty")

    extension = PurePosixPath(filename.lower()).suffix
    rule = ALLOWED_EVIDENCE_FILES.get(extension)
    if rule is None:
        allowed = ", ".join(sorted(ALLOWED_EVIDENCE_FILES))
        raise ValueError(
            f"File type '{extension or 'unknown'}' is not allowed. Allowed: {allowed}"
        )
    if not _matches_signature(extension, data):
        raise ValueError("File content does not match its extension")
    return rule