import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone, tzinfo
from io import BytesIO
from pathlib import PurePosixPath
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import settings
from app.services.parser_types import ParsedChat, ParsedMessage, ParsingError

_INVISIBLE_PREFIX = "\u200e\u200f\u202a\u202b\u202c\ufeff"
_SPACE_VARIANTS = {"\u202f": " ", "\u00a0": " ", "\u2009": " "}

_DATE = r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})"
_TIME = r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s?([AaPp]\.?\s?[Mm]\.?)?"

# Android: 12/01/2026, 10:15 pm - Name: message
_ANDROID = re.compile("^" + _DATE + r",?\s+" + _TIME + r"\s+[-\u2013]\s+(.*)$")
# iOS: [12/01/2026, 22:15:03] Name: message
_IOS = re.compile(r"^\[" + _DATE + r",?\s+" + _TIME + r"\]\s+(.*)$")
_SENDER = re.compile(r"^([^:]{1,80}?):\s(.*)$", re.DOTALL)


@dataclass
class _Block:
    parts: tuple  # (a, b, year, hour, minute, second, am/pm)
    rest: str
    extra: list[str] = field(default_factory=list)


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _normalize(line: str) -> str:
    for old, new in _SPACE_VARIANTS.items():
        line = line.replace(old, new)
    return line.lstrip(_INVISIBLE_PREFIX)


def _match_header(line: str) -> tuple[tuple, str] | None:
    match = _ANDROID.match(line) or _IOS.match(line)
    if match is None:
        return None
    return match.groups()[:7], match.group(8)


def _split_blocks(text: str) -> list[_Block]:
    blocks: list[_Block] = []
    for raw_line in text.split("\n"):
        line = _normalize(raw_line.rstrip("\r"))
        header = _match_header(line)
        if header is not None:
            parts, rest = header
            blocks.append(_Block(parts, rest))
            if len(blocks) > settings.MAX_CHAT_MESSAGES:
                raise ParsingError(
                    f"The chat has more than {settings.MAX_CHAT_MESSAGES} messages"
                )
        elif blocks:
            blocks[-1].extra.append(line)  # continuation of a multi-line message
    return blocks


def _detect_date_order(blocks: list[_Block]) -> tuple[str, bool]:
    """Return (order, assumed). Order is decided by values above 12 in the chat."""
    first_above_12 = any(int(b.parts[0]) > 12 for b in blocks)
    second_above_12 = any(int(b.parts[1]) > 12 for b in blocks)
    if first_above_12 and second_above_12:
        raise ParsingError("The chat contains inconsistent date formats")
    if first_above_12:
        return "DMY", False
    if second_above_12:
        return "MDY", False
    return "DMY", True


def _chat_timezone() -> tuple[tzinfo, str]:
    try:
        return ZoneInfo(settings.CHAT_TIMEZONE), settings.CHAT_TIMEZONE
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc, "UTC"


def _build_datetime(parts: tuple, order: str, tz: tzinfo) -> datetime | None:
    first, second, year, hour, minute, sec, am_pm = parts
    day, month = (int(first), int(second)) if order == "DMY" else (int(second), int(first))
    year_value = int(year)
    if year_value < 100:
        year_value += 2000
    hour_value = int(hour)
    if am_pm:
        is_pm = am_pm.strip().lower().startswith("p")
        hour_value = hour_value % 12 + (12 if is_pm else 0)
    try:
        return datetime(year_value, month, day, hour_value, int(minute), int(sec or 0), tzinfo=tz)
    except ValueError:
        return None


def _read_chat_from_zip(data: bytes) -> tuple[str, bytes]:
    """Read the chat .txt from a zip in memory. Nothing is extracted to disk."""
    try:
        archive = zipfile.ZipFile(BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ParsingError("The zip file is corrupted or not a valid zip") from exc

    with archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if len(infos) > settings.MAX_ZIP_ENTRIES:
            raise ParsingError("The zip file contains too many files")

        def base_name(info: zipfile.ZipInfo) -> str:
            return PurePosixPath(info.filename.replace("\\", "/")).name

        text_files = [info for info in infos if base_name(info).lower().endswith(".txt")]
        if not text_files:
            raise ParsingError("No .txt chat file was found inside the zip")

        chosen = next(
            (info for info in text_files if "chat" in base_name(info).lower()), None
        ) or max(text_files, key=lambda info: info.file_size)

        if chosen.flag_bits & 0x1:
            raise ParsingError("Encrypted zip files are not supported")

        limit = settings.MAX_ZIP_UNCOMPRESSED_MB * 1024 * 1024
        if chosen.file_size > limit:
            raise ParsingError("The chat file inside the zip is too large")

        try:
            with archive.open(chosen) as handle:
                content = handle.read(limit + 1)  # bounded read, the declared size can lie
        except (NotImplementedError, RuntimeError, zipfile.BadZipFile) as exc:
            raise ParsingError("The chat file inside the zip could not be read") from exc
        if len(content) > limit:
            raise ParsingError("The chat file inside the zip is too large")
        return base_name(chosen), content


def parse_chat(data: bytes, *, is_zip: bool) -> ParsedChat:
    source_file: str | None = None
    if is_zip:
        source_file, data = _read_chat_from_zip(data)

    blocks = _split_blocks(_decode(data))
    if not blocks:
        raise ParsingError("No WhatsApp-style messages were found in this file")

    order, order_assumed = _detect_date_order(blocks)
    tz, tz_name = _chat_timezone()

    messages: list[ParsedMessage] = []
    participants: dict[str, None] = {}
    system_count = 0

    for index, block in enumerate(blocks, start=1):
        sent_at = _build_datetime(block.parts, order, tz)
        match = _SENDER.match(block.rest)
        if match:
            sender: str | None = match.group(1).strip()
            text = match.group(2)
            method = "whatsapp_chat"
            participants.setdefault(sender, None)
        else:
            sender = None
            text = block.rest
            method = "whatsapp_system"
            system_count += 1

        if block.extra:
            text = text + "\n" + "\n".join(block.extra)
        messages.append(
            ParsedMessage(index, sender, text.strip() or "(empty message)", sent_at, method)
        )

    times = [m.sent_at for m in messages if m.sent_at is not None]
    return ParsedChat(
        messages=messages,
        participants=list(participants),
        system_message_count=system_count,
        date_order=order,
        date_order_assumed=order_assumed,
        timezone_name=tz_name,
        first_message_at=min(times) if times else None,
        last_message_at=max(times) if times else None,
        source_file=source_file,
    )