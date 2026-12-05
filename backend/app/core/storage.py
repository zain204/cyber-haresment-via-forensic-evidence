from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = BACKEND_DIR / "storage" / "evidence"


def _resolve(stored_filename: str) -> Path:
    """Resolve a stored filename and make sure it stays inside the evidence folder."""
    base = EVIDENCE_DIR.resolve()
    path = (base / stored_filename).resolve()
    if path.parent != base:
        raise ValueError("Invalid storage path")
    return path


def save_evidence_file(stored_filename: str, data: bytes) -> str:
    """Write an already encrypted file. Fails if the file exists. Returns the relative path."""
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path = _resolve(stored_filename)
    with open(path, "xb") as file:
        file.write(data)
    return f"evidence/{stored_filename}"


def read_evidence_file(stored_filename: str) -> bytes:
    return _resolve(stored_filename).read_bytes()


def delete_evidence_file(stored_filename: str) -> None:
    _resolve(stored_filename).unlink(missing_ok=True)