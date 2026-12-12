import zipfile
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from io import BytesIO
from zoneinfo import ZoneInfo

import pytest

from app.core.config import settings
from app.core.constants import EntityType
from app.services import chat_parser_service, email_parser_service, header_analysis_service
from app.services.entity_service import extract_entities
from app.services.parser_types import ParsingError

KARACHI = ZoneInfo("Asia/Karachi")

CHAT = (
    "12/01/2026, 10:15 pm - Messages and calls are end-to-end encrypted.\n"
    "12/01/2026, 10:16 pm - +92 300 1234567: First message\n"
    "12/01/2026, 10:17 pm - +92 300 1234567: Second line one\n"
    "second line two\n"
    "13/01/2026, 09:05 am - Ayesha: Reply\n"
)

EMAIL = (
    'From: "Unknown Person" <hacker123@example.com>\n'
    "To: victim@example.org\n"
    "Reply-To: other-address@example.net\n"
    "Subject: Last warning\n"
    "Date: Mon, 12 Jan 2026 22:20:00 +0500\n"
    "Message-ID: <abc123@example.com>\n"
    "Received: from mail.example.com ([93.184.216.34]) by mx.example.org; Mon, 12 Jan 2026 22:20:05 +0500\n"
    "Received: from [192.168.1.5] (unknown [151.101.1.69]) by mail.example.com; Mon, 12 Jan 2026 22:19:58 +0500\n"
    "Authentication-Results: mx.example.org; spf=fail smtp.mailfrom=example.com; dkim=none; dmarc=fail\n"
    "Content-Type: text/plain; charset=utf-8\n"
    "\n"
    "Send Rs 100000 or I will leak your pictures.\n"
)


def parse_chat(text: str, *, is_zip: bool = False):
    return chat_parser_service.parse_chat(text.encode("utf-8"), is_zip=is_zip)


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def found(text: str, entity_type: EntityType) -> set[str]:
    return {item.value for item in extract_entities(text) if item.entity_type == entity_type}


# ---------- entities ----------

@pytest.mark.parametrize(
    "raw",
    ["03001234567", "+92 300 1234567", "0092-300-1234567", "923001234567", "0300 1234567"],
)
def test_pakistani_phone_numbers_are_normalized(raw):
    assert found(f"call me on {raw} now", EntityType.PHONE) == {"+923001234567"}


def test_emails_urls_and_usernames():
    text = "Write to Hacker123@Example.COM or see https://example.com/pay. Add @blackmailer99 now"
    assert found(text, EntityType.EMAIL) == {"hacker123@example.com"}
    assert found(text, EntityType.URL) == {"https://example.com/pay"}
    assert found(text, EntityType.USERNAME) == {"@blackmailer99"}


def test_an_email_address_is_not_a_username():
    assert found("mail me at someone@example.org", EntityType.USERNAME) == set()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Rs. 50,000 bhejo", "Rs. 50,000"),
        ("Send PKR 5000 now", "PKR 5000"),
        ("I want $200", "$200"),
        ("pay 50000 rupees today", "50000 rupees"),
        ("give 2 lakh rupees", "2 lakh rupees"),
    ],
)
def test_amounts_are_found(text, expected):
    assert expected in found(text, EntityType.AMOUNT)


def test_plain_text_has_no_entities():
    assert extract_entities("hello how are you") == []


# ---------- WhatsApp chat ----------

def test_android_chat_is_parsed():
    chat = parse_chat(CHAT)
    assert len(chat.messages) == 4
    assert chat.system_message_count == 1
    assert chat.participants == ["+92 300 1234567", "Ayesha"]
    assert (chat.date_order, chat.date_order_assumed) == ("DMY", False)
    assert chat.timezone_name == "Asia/Karachi"
    assert chat.messages[1].sent_at == datetime(2026, 1, 12, 22, 16, tzinfo=KARACHI)
    assert chat.messages[0].sender is None and chat.messages[0].method == "whatsapp_system"


def test_multi_line_messages_are_joined():
    chat = parse_chat(CHAT)
    assert chat.messages[2].text == "Second line one\nsecond line two"


def test_ios_format_is_parsed():
    chat = parse_chat("[12/01/2026, 22:15:03] Name: hello\n")
    assert chat.messages[0].sender == "Name"
    assert chat.messages[0].sent_at == datetime(2026, 1, 12, 22, 15, 3, tzinfo=KARACHI)


def test_month_first_dates_are_detected():
    chat = parse_chat("01/13/2026, 10:15 pm - A: hi\n")
    assert chat.date_order == "MDY" and not chat.date_order_assumed
    assert chat.messages[0].sent_at == datetime(2026, 1, 13, 22, 15, tzinfo=KARACHI)


def test_ambiguous_dates_are_marked_as_assumed():
    chat = parse_chat("12/01/2026, 10:15 pm - A: hi\n")
    assert (chat.date_order, chat.date_order_assumed) == ("DMY", True)


def test_inconsistent_date_formats_are_rejected():
    with pytest.raises(ParsingError):
        parse_chat("13/01/2026, 10:15 pm - A: hi\n01/13/2026, 10:16 pm - A: hi\n")


def test_special_space_before_am_pm_and_midnight():
    chat = parse_chat("12/01/2026, 12:05\u202fam - A: hi\n")
    assert chat.messages[0].sent_at == datetime(2026, 1, 12, 0, 5, tzinfo=KARACHI)


def test_an_impossible_date_keeps_the_message_without_a_time():
    chat = parse_chat("31/02/2026, 10:15 pm - A: hi\n")
    assert chat.messages[0].sent_at is None and chat.messages[0].text == "hi"


def test_old_windows_encoding_is_read():
    data = "12/01/2026, 10:15 pm - A: caf\xe9\n".encode("cp1252")
    assert chat_parser_service.parse_chat(data, is_zip=False).messages[0].text == "caf\u00e9"


def test_text_without_messages_is_rejected():
    with pytest.raises(ParsingError):
        parse_chat("this is not a chat export\n")


def test_message_limit_is_enforced(monkeypatch):
    monkeypatch.setattr(settings, "MAX_CHAT_MESSAGES", 2)
    with pytest.raises(ParsingError):
        parse_chat("12/01/2026, 10:15 pm - A: 1\n12/01/2026, 10:16 pm - A: 2\n12/01/2026, 10:17 pm - A: 3\n")


def test_zip_with_chat_is_parsed_and_the_chat_file_is_preferred():
    data = make_zip({"notes.txt": b"x" * 500, "WhatsApp Chat with A.txt": CHAT.encode(), "IMG-1.jpg": b"x"})
    chat = chat_parser_service.parse_chat(data, is_zip=True)
    assert len(chat.messages) == 4 and chat.source_file == "WhatsApp Chat with A.txt"


def test_zip_without_a_text_file_is_rejected():
    with pytest.raises(ParsingError, match="No .txt"):
        chat_parser_service.parse_chat(make_zip({"IMG-1.jpg": b"x"}), is_zip=True)


def test_corrupted_zip_is_rejected():
    with pytest.raises(ParsingError, match="corrupted"):
        chat_parser_service.parse_chat(b"this is not a zip", is_zip=True)


def test_zip_with_too_many_files_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "MAX_ZIP_ENTRIES", 2)
    data = make_zip({"a.txt": b"1", "b.txt": b"2", "c.txt": b"3"})
    with pytest.raises(ParsingError, match="too many"):
        chat_parser_service.parse_chat(data, is_zip=True)


def test_zip_bomb_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "MAX_ZIP_UNCOMPRESSED_MB", 1)
    data = make_zip({"chat.txt": b"a" * 2_000_000})  # tiny when compressed, 2 MB when read
    assert len(data) < 100_000
    with pytest.raises(ParsingError, match="too large"):
        chat_parser_service.parse_chat(data, is_zip=True)


# ---------- email ----------

def test_email_fields_are_read():
    parsed = email_parser_service.parse_email(EMAIL.encode())
    assert parsed.from_address == "hacker123@example.com"
    assert parsed.from_display == "Unknown Person"
    assert parsed.to_addresses == ["victim@example.org"]
    assert parsed.reply_to == ["other-address@example.net"]
    assert parsed.subject == "Last warning"
    assert parsed.message_id == "<abc123@example.com>"
    assert parsed.sent_at == datetime(2026, 1, 12, 22, 20, tzinfo=timezone(timedelta(hours=5)))
    assert "leak your pictures" in parsed.body_text


def test_html_email_is_converted_to_text():
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = "a@x.org", "b@x.org", "Hi"
    message["Date"] = "Mon, 12 Jan 2026 22:20:00 +0500"
    message.set_content("<p>Hello <b>world</b></p><script>evil()</script>", subtype="html")
    parsed = email_parser_service.parse_email(message.as_bytes())
    assert "Hello world" in parsed.body_text and "evil" not in parsed.body_text


def test_attachments_are_listed_without_being_stored():
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = "a@x.org", "b@x.org", "Files"
    message.set_content("see attachment")
    message.add_attachment(b"data", maintype="application", subtype="pdf", filename="a.pdf")
    parsed = email_parser_service.parse_email(message.as_bytes())
    assert [(a.filename, a.content_type, a.size) for a in parsed.attachments] == [
        ("a.pdf", "application/pdf", 4)
    ]


def test_a_file_that_is_not_an_email_is_rejected():
    with pytest.raises(ParsingError):
        email_parser_service.parse_email(b"just some random text")


# ---------- email headers ----------

def analyze(text: str) -> dict:
    return header_analysis_service.analyze_headers(text.encode())


def test_header_analysis_finds_origin_authentication_and_flags():
    result = analyze(EMAIL)
    assert result["originating_ip_candidate"]["ip"] == "151.101.1.69"
    assert result["authentication"] == {"spf": "fail", "dkim": "none", "dmarc": "fail"}
    assert {"spf_failed", "dmarc_failed", "reply_to_differs_from_sender"} <= set(result["flags"])
    assert result["notes"]


def test_private_addresses_are_not_reported_as_origin():
    text = "From: a@example.com\nMessage-ID: <1@example.com>\nReceived: from x ([10.0.0.1]) by y;\n\nbody\n"
    result = analyze(text)
    assert result["originating_ip_candidate"] is None
    assert result["received_hops"][0]["public_ips"] == []


def test_invalid_ip_text_is_ignored():
    result = analyze("From: a@example.com\nReceived: from x (999.999.1.1) by y;\n\nbody\n")
    assert result["received_hops"][0]["ips"] == []


def test_public_ipv6_is_found():
    result = analyze("From: a@example.com\nReceived: from x ([IPv6:2606:4700:4700::1111]) by y;\n\nbody\n")
    assert result["originating_ip_candidate"]["ip"] == "2606:4700:4700::1111"


def test_missing_headers_and_return_path_mismatch_are_flagged():
    flags = set(analyze("From: a@example.com\nReturn-Path: <bounce@other.org>\n\nbody\n")["flags"])
    assert {"no_received_headers", "missing_message_id", "return_path_differs_from_sender"} <= flags