from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    INVESTIGATOR = "investigator"
    COMPLAINANT = "complainant"


class CaseStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_INVESTIGATION = "under_investigation"
    RESOLVED = "resolved"
    CLOSED = "closed"


class CasePriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SourcePlatform(StrEnum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    SMS = "sms"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    OTHER = "other"


class EvidenceType(StrEnum):
    SCREENSHOT = "screenshot"
    EMAIL = "email"
    CHAT_EXPORT = "chat_export"
    PDF = "pdf"
    AUDIO = "audio"
    OTHER = "other"


class EvidenceStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    ANALYZED = "analyzed"
    FAILED = "failed"


class IntegrityStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    TAMPERED = "tampered"


class CustodyAction(StrEnum):
    UPLOADED = "uploaded"
    VIEWED = "viewed"
    DOWNLOADED = "downloaded"
    ANALYZED = "analyzed"
    REVIEWED = "reviewed"
    VERIFIED = "verified"
    REPORT_GENERATED = "report_generated"


class Language(StrEnum):
    ENGLISH = "english"
    URDU = "urdu"
    ROMAN_URDU = "roman_urdu"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class HarassmentCategory(StrEnum):
    BLACKMAIL = "blackmail"
    THREAT = "threat"
    SEXUAL_HARASSMENT = "sexual_harassment"
    STALKING = "stalking"
    HATE_SPEECH = "hate_speech"
    DEFAMATION = "defamation"
    NONE = "none"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReviewDecision(StrEnum):
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    MODIFIED = "modified"


class EntityType(StrEnum):
    PHONE = "phone"
    EMAIL = "email"
    USERNAME = "username"
    URL = "url"
    AMOUNT = "amount"


class LedgerEventType(StrEnum):
    UPLOADED = "uploaded"
    TRANSFERRED = "transferred"
    VERIFIED = "verified"
    REPORT_GENERATED = "report_generated"


class LedgerType(StrEnum):
    LOCAL = "local"
    ETHEREUM = "ethereum"


class ReportStatus(StrEnum):
    DRAFT = "draft"
    FINAL = "final"