import re
from pathlib import PurePosixPath

from fastapi import HTTPException, UploadFile, status

CHUNK_SIZE = 1024 * 1024  # 1 MB


def sanitize_filename(name: str | None) -> str:
    """Keep only the base name and remove control characters."""
    cleaned = (name or "").replace("\\", "/")
    cleaned = PurePosixPath(cleaned).name
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned).strip()
    return cleaned[-200:] if cleaned else "unnamed"


def read_upload_limited(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks and stop as soon as it exceeds the limit."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = file.file.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File is too large. Maximum size is {max_bytes // (1024 * 1024)} MB",
            )
        chunks.append(chunk)
    return b"".join(chunks)