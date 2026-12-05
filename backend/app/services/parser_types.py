from dataclasses import dataclass
from datetime import datetime


class ParsingError(ValueError):
    """Raised when an evidence file cannot be parsed."""


@dataclass(frozen=True)
class ParsedMessage:
    sequence_no: int
    sender: str | None
    text: str
    sent_at: datetime | None
    method: str


@dataclass(frozen=True)
class ParsedChat:
    messages: list[ParsedMessage]
    participants: list[str]
    system_message_count: int
    date_order: str  # "DMY" or "MDY"
    date_order_assumed: bool
    timezone_name: str
    first_message_at: datetime | None
    last_message_at: datetime | None
    source_file: str | None  # chat file name inside a zip, if any


@dataclass(frozen=True)
class EmailAttachment:
    filename: str | None
    content_type: str
    size: int


@dataclass(frozen=True)
class ParsedEmail:
    from_display: str | None
    from_address: str | None
    to_addresses: list[str]
    cc_addresses: list[str]
    reply_to: list[str]
    subject: str
    sent_at: datetime | None
    message_id: str | None
    body_text: str
    attachments: list[EmailAttachment]