import ipaddress
import re
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parseaddr
from typing import Any

from app.services.parser_types import ParsingError

_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?!\d|\.\d)")
_IPV6 = re.compile(r"\[(?:IPv6:)?([0-9A-Fa-f:]{3,45})\]")
_AUTH_RESULT = re.compile(r"\b(spf|dkim|dmarc)\s*=\s*([A-Za-z]+)", re.IGNORECASE)
_SPF_WORDS = {"pass", "fail", "softfail", "neutral", "none", "temperror", "permerror"}
_MAX_HOPS = 50

_NOTES = [
    "Only Received headers added by servers you trust are reliable; lower hops can be forged.",
    "Many webmail providers hide the sender's own IP address.",
    "Flags are indicators for the investigator, not proof of spoofing or guilt.",
]


def _domain_of(address: str | None) -> str | None:
    if not address or "@" not in address:
        return None
    return address.rsplit("@", 1)[1].strip().strip(">").lower() or None


def _find_ips(text: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    found = []
    for candidate in _IPV4.findall(text) + _IPV6.findall(text):
        try:
            found.append(ipaddress.ip_address(candidate))
        except ValueError:
            continue
    return found


def _authentication(msg) -> dict[str, str | None]:
    results: dict[str, str | None] = {"spf": None, "dkim": None, "dmarc": None}
    for value in msg.get_all("Authentication-Results", []):
        for mechanism, outcome in _AUTH_RESULT.findall(str(value)):
            key = mechanism.lower()
            if results[key] is None:
                results[key] = outcome.lower()

    if results["spf"] is None:
        received_spf = msg.get("Received-SPF")
        if received_spf:
            first_word = str(received_spf).strip().split(" ", 1)[0].lower()
            if first_word in _SPF_WORDS:
                results["spf"] = first_word
    return results


def analyze_headers(data: bytes) -> dict[str, Any]:
    try:
        msg = BytesParser(policy=policy.default).parsebytes(data, headersonly=True)
    except Exception as exc:
        raise ParsingError("The email headers could not be read") from exc

    # Received headers are added on top, so index 0 is the most recent hop
    received = [" ".join(str(v).split()) for v in msg.get_all("Received", [])][:_MAX_HOPS]
    hops = []
    for index, header in enumerate(received):
        ips = _find_ips(header)
        hops.append(
            {
                "index": index,
                "ips": [str(ip) for ip in ips],
                "public_ips": [str(ip) for ip in ips if ip.is_global],
                "summary": header[:300],
            }
        )

    origin = None
    for hop in reversed(hops):  # oldest hop first
        if hop["public_ips"]:
            origin = {"ip": hop["public_ips"][0], "hop_index": hop["index"]}
            break

    x_ip = msg.get("X-Originating-IP") or msg.get("X-Sender-IP")
    x_originating_ip = str(x_ip).strip("[] ") if x_ip else None

    authentication = _authentication(msg)

    _, from_address = parseaddr(str(msg.get("From", "")))
    from_address = from_address.lower()
    _, return_path = parseaddr(str(msg.get("Return-Path", "")))
    return_path = return_path.lower()
    reply_to = [
        address.lower()
        for _, address in getaddresses([str(v) for v in msg.get_all("Reply-To", [])])
        if address
    ]
    message_id = str(msg.get("Message-ID", "")).strip()

    from_domain = _domain_of(from_address)
    return_path_domain = _domain_of(return_path)
    reply_to_domains = {_domain_of(address) for address in reply_to}

    flags: list[str] = []
    if authentication["spf"] in ("fail", "softfail"):
        flags.append("spf_failed")
    if authentication["dkim"] == "fail":
        flags.append("dkim_failed")
    if authentication["dmarc"] == "fail":
        flags.append("dmarc_failed")
    if not any(authentication.values()):
        flags.append("no_authentication_results")
    if from_domain and return_path_domain and from_domain != return_path_domain:
        flags.append("return_path_differs_from_sender")
    if from_domain and reply_to_domains and from_domain not in reply_to_domains:
        flags.append("reply_to_differs_from_sender")
    if not message_id:
        flags.append("missing_message_id")
    if not hops:
        flags.append("no_received_headers")

    return {
        "received_hops": hops,
        "originating_ip_candidate": origin,
        "x_originating_ip": x_originating_ip,
        "authentication": authentication,
        "sender": {
            "from": from_address or None,
            "return_path": return_path or None,
            "reply_to": reply_to,
            "message_id_domain": _domain_of(message_id.strip("<>")),
        },
        "flags": flags,
        "notes": _NOTES,
    }