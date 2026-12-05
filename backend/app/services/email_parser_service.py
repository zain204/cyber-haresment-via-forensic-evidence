from datetime import timezone
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parseaddr, parsedate_to_datetime
from html.parser import HTMLParser

from app.services.parser_types import EmailAttachment, ParsedEmail, ParsingError

MAX_BODY_CHARS = 200_000
MAX_ATTACHMENTS = 100


class _TextExtractor(HTMLParser):
    """Turn an HTML body into plain text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1
        elif tag in ("br", "p", "div", "tr", "li"):
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self._parts.append(data)

    def text(self) -> str:
        lines = [line.strip() for line in "".join(self._parts).splitlines()]
        return "\n".join(line for line in lines if line)


def _addresses(msg, header: str) -> list[str]:
    values = [str(value) for value in msg.get_all(header, [])]
    return [address.strip().lower() for _, address in getaddresses(values) if address]


def _extract_body(msg) -> str:
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
        if part is None:
            return ""
        content = part.get_content()
        if part.get_content_type() == "text/html":
            extractor = _TextExtractor()
            extractor.feed(content)
            content = extractor.text()
    except Exception:  # unknown charset, broken parts and similar
        return ""
    return content.strip()[:MAX_BODY_CHARS]


def parse_email(data: bytes) -> ParsedEmail:
    try:
        msg = BytesParser(policy=policy.default).parsebytes(data)
    except Exception as exc:
        raise ParsingError("The email file could not be parsed") from exc

    if not any(msg.get(name) for name in ("From", "Subject", "Date", "Message-ID")):
        raise ParsingError("This file does not look like an email (.eml)")

    from_display, from_address = parseaddr(str(msg.get("From", "")))

    sent_at = None
    raw_date = msg.get("Date")
    if raw_date:
        try:
            sent_at = parsedate_to_datetime(str(raw_date))
            if sent_at.tzinfo is None:
                sent_at = sent_at.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError, IndexError):
            sent_at = None

    attachments: list[EmailAttachment] = []
    for part in msg.iter_attachments():
        if len(attachments) >= MAX_ATTACHMENTS:
            break
        try:
            size = len(part.get_payload(decode=True) or b"")
        except Exception:
            size = 0
        attachments.append(
            EmailAttachment(part.get_filename(), part.get_content_type(), size)
        )

    return ParsedEmail(
        from_display=from_display or None,
        from_address=from_address.lower() or None,
        to_addresses=_addresses(msg, "To"),
        cc_addresses=_addresses(msg, "Cc"),
        reply_to=_addresses(msg, "Reply-To"),
        subject=str(msg.get("Subject", "")).strip(),
        sent_at=sent_at,
        message_id=str(msg.get("Message-ID", "")).strip() or None,
        body_text=_extract_body(msg),
        attachments=attachments,
    )