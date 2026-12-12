import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest

from app.blockchain.local_ledger_adapter import compute_record_hash
from app.core import security
from app.core.config import settings
from app.core.constants import EvidenceType, LedgerEventType
from app.middleware import rate_limiter
from app.services import blockchain_service, encryption_service, hashing_service
from app.utils import file_utils
from app.utils.validators import validate_evidence_file, validate_password_strength


# ---------- passwords and tokens ----------

def test_password_hash_roundtrip():
    hashed = security.hash_password("Passw0rd123")
    assert hashed != "Passw0rd123"
    assert security.verify_password("Passw0rd123", hashed)
    assert not security.verify_password("Wrong0rd123", hashed)
    assert not security.verify_password("Passw0rd123", "not-a-hash")


def test_access_token_roundtrip():
    token, expires_in = security.create_access_token("user-1", "admin")
    payload = security.decode_access_token(token)
    assert payload["sub"] == "user-1"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"
    assert expires_in == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def test_modified_token_is_rejected():
    token, _ = security.create_access_token("user-1", "admin")
    header, payload, signature = token.split(".")
    signature = signature[:5] + ("A" if signature[5] != "A" else "B") + signature[6:]
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access_token(".".join([header, payload, signature]))


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", -1)
    token, _ = security.create_access_token("user-1", "admin")
    with pytest.raises(jwt.ExpiredSignatureError):
        security.decode_access_token(token)


def test_token_signed_with_another_key_is_rejected():
    forged = jwt.encode({"sub": "x", "type": "access"}, "another-key-0123456789-0123456789", algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access_token(forged)


def test_unsigned_token_is_rejected():
    unsigned = jwt.encode({"sub": "x", "type": "access"}, key=None, algorithm="none")
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access_token(unsigned)


def test_refresh_tokens_are_random_and_stored_hashed():
    first, second = security.generate_refresh_token(), security.generate_refresh_token()
    assert first != second and len(first) >= 40
    assert security.hash_token(first) == security.hash_token(first)
    assert security.hash_token(first) != security.hash_token(second)
    assert len(security.hash_token(first)) == 64 and first not in security.hash_token(first)


# ---------- validators and filenames ----------

@pytest.mark.parametrize("password", ["Ab1", "onlyletters", "12345678", "a1" * 40])
def test_weak_passwords_are_rejected(password):
    with pytest.raises(ValueError):
        validate_password_strength(password)


def test_good_password_is_accepted():
    assert validate_password_strength("Passw0rd123") == "Passw0rd123"


VALID_FILES = [
    ("shot.png", b"\x89PNG\r\n\x1a\n" + b"0" * 16, EvidenceType.SCREENSHOT, "image/png"),
    ("shot.JPG", b"\xff\xd8\xff\xe0" + b"0" * 16, EvidenceType.SCREENSHOT, "image/jpeg"),
    ("shot.webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ", EvidenceType.SCREENSHOT, "image/webp"),
    ("mail.eml", b"From: a@b.org\n\nhello", EvidenceType.EMAIL, "message/rfc822"),
    ("chat.txt", b"12/01/2026, 10:15 pm - A: hi", EvidenceType.CHAT_EXPORT, "text/plain"),
    ("chat.zip", b"PK\x03\x04" + b"0" * 16, EvidenceType.CHAT_EXPORT, "application/zip"),
    ("doc.pdf", b"%PDF-1.7\n", EvidenceType.PDF, "application/pdf"),
]

INVALID_FILES = [
    ("run.exe", b"MZ\x90\x00"),
    ("fake.png", b"plain text"),
    ("photo.png", b"\xff\xd8\xff\xe0 jpeg data"),
    ("notes.txt", b"binary\x00data"),
    ("noextension", b"hello"),
    ("empty.txt", b""),
]


@pytest.mark.parametrize("filename,data,evidence_type,mime", VALID_FILES)
def test_valid_evidence_files_are_accepted(filename, data, evidence_type, mime):
    assert validate_evidence_file(filename, data) == (evidence_type, mime)


@pytest.mark.parametrize("filename,data", INVALID_FILES)
def test_invalid_evidence_files_are_rejected(filename, data):
    with pytest.raises(ValueError):
        validate_evidence_file(filename, data)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\x\\evil.png", "evil.png"),
        ("a\x00b.txt", "ab.txt"),
        ("", "unnamed"),
        (None, "unnamed"),
    ],
)
def test_filenames_are_sanitized(raw, expected):
    assert file_utils.sanitize_filename(raw) == expected


def test_long_filenames_keep_their_extension():
    cleaned = file_utils.sanitize_filename("a" * 500 + ".png")
    assert len(cleaned) <= 200 and cleaned.endswith(".png")


# ---------- hashing and encryption ----------

def test_sha256_known_value():
    assert (
        hashing_service.sha256_hex(b"abc")
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_encryption_roundtrip():
    data = b"private evidence content"
    token = encryption_service.encrypt(data)
    assert data not in token
    assert encryption_service.decrypt(token) == data
    assert encryption_service.encrypt(data) != token  # random IV


def test_modified_ciphertext_is_detected():
    token = bytearray(encryption_service.encrypt(b"private evidence content"))
    index = len(token) // 2
    token[index] = ord("A") if token[index] != ord("A") else ord("B")
    with pytest.raises(ValueError):
        encryption_service.decrypt(bytes(token))


# ---------- ledger hashing ----------

def _record(**overrides):
    values = dict(
        previous_hash=None,
        event_type=LedgerEventType.UPLOADED,
        anonymized_case_id="a" * 64,
        data_hash="b" * 64,
        evidence_id=uuid.UUID(int=1),
        report_id=None,
        custody_entry_id=None,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    values.update(overrides)
    return values


def test_record_hash_is_deterministic():
    assert compute_record_hash(**_record()) == compute_record_hash(**_record())


@pytest.mark.parametrize(
    "change",
    [
        {"previous_hash": "c" * 64},
        {"event_type": LedgerEventType.VERIFIED},
        {"anonymized_case_id": "d" * 64},
        {"data_hash": "e" * 64},
        {"evidence_id": uuid.UUID(int=2)},
        {"custody_entry_id": uuid.UUID(int=3)},
        {"created_at": datetime(2026, 1, 1, 0, 0, 1, tzinfo=timezone.utc)},
    ],
)
def test_record_hash_changes_when_any_field_changes(change):
    assert compute_record_hash(**_record(**change)) != compute_record_hash(**_record())


def test_record_hash_ignores_the_timezone_used_to_write_the_time():
    utc_time = datetime(2026, 1, 1, 7, 0, tzinfo=timezone.utc)
    local_time = utc_time.astimezone(timezone(timedelta(hours=5)))
    assert compute_record_hash(**_record(created_at=utc_time)) == compute_record_hash(
        **_record(created_at=local_time)
    )


def test_case_ids_are_anonymized_consistently():
    case_id = uuid.uuid4()
    first = blockchain_service.anonymize_case_id(case_id)
    assert first == blockchain_service.anonymize_case_id(case_id)
    assert first != blockchain_service.anonymize_case_id(uuid.uuid4())
    assert len(first) == 64 and str(case_id) not in first


# ---------- rate limiter ----------

class FakeClock:
    now = 1000.0


@pytest.fixture
def limiter_and_clock(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(rate_limiter, "time", SimpleNamespace(monotonic=lambda: clock.now))
    return rate_limiter.SlidingWindowLimiter(), clock


def test_limiter_blocks_after_the_limit(limiter_and_clock):
    limiter, _ = limiter_and_clock
    key = ("1.1.1.1", "login")
    assert [limiter.check(key, 3)[0] for _ in range(3)] == [True, True, True]
    allowed, retry_after = limiter.check(key, 3)
    assert allowed is False and 1 <= retry_after <= 60


def test_limiter_allows_again_after_the_window(limiter_and_clock):
    limiter, clock = limiter_and_clock
    key = ("1.1.1.1", "login")
    for _ in range(3):
        limiter.check(key, 3)
    assert limiter.check(key, 3)[0] is False
    clock.now += 61
    assert limiter.check(key, 3)[0] is True


def test_limiter_keys_are_independent(limiter_and_clock):
    limiter, _ = limiter_and_clock
    limiter.check(("1.1.1.1", "login"), 1)
    assert limiter.check(("1.1.1.1", "login"), 1)[0] is False
    assert limiter.check(("2.2.2.2", "login"), 1)[0] is True
    assert limiter.check(("1.1.1.1", "register"), 1)[0] is True


def test_limiter_forgets_idle_keys(limiter_and_clock):
    limiter, clock = limiter_and_clock
    limiter.check(("old", "login"), 5)
    clock.now += 200
    limiter.check(("new", "login"), 5)  # triggers the cleanup
    assert ("old", "login") not in limiter._hits