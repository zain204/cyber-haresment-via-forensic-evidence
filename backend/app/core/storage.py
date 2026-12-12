from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BACKEND_DIR / "storage"
EVIDENCE_DIR = STORAGE_DIR / "evidence"
REPORTS_DIR = STORAGE_DIR / "reports"


def _resolve(directory: Path, stored_filename: str) -> Path:
    """Resolve a stored filename and make sure it stays inside its folder."""
    base = directory.resolve()
    path = (base / stored_filename).resolve()
    if path.parent != base:
        raise ValueError("Invalid storage path")
    return path


def _save(directory: Path, stored_filename: str, data: bytes) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    path = _resolve(directory, stored_filename)
    with open(path, "xb") as file:  # fails if the file already exists
        file.write(data)


def save_evidence_file(stored_filename: str, data: bytes) -> str:
    """Write an already encrypted evidence file. Returns the relative path."""
    _save(EVIDENCE_DIR, stored_filename, data)
    return f"evidence/{stored_filename}"


def read_evidence_file(stored_filename: str) -> bytes:
    return _resolve(EVIDENCE_DIR, stored_filename).read_bytes()


def delete_evidence_file(stored_filename: str) -> None:
    _resolve(EVIDENCE_DIR, stored_filename).unlink(missing_ok=True)


def save_report_file(stored_filename: str, data: bytes) -> str:
    """Write an already encrypted report file. Returns the relative path."""
    _save(REPORTS_DIR, stored_filename, data)
    return f"reports/{stored_filename}"


def read_report_file(stored_filename: str) -> bytes:
    return _resolve(REPORTS_DIR, stored_filename).read_bytes()


def delete_report_file(stored_filename: str) -> None:
    _resolve(REPORTS_DIR, stored_filename).unlink(missing_ok=True)