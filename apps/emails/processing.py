import hashlib
import unicodedata
from email.header import decode_header, make_header
from email.parser import Parser
from email.policy import default
from email.utils import getaddresses, parsedate_to_datetime

from django.utils import timezone


def content_fingerprint(raw_content):
    """Hash full email text while treating newline styles and outer whitespace consistently."""
    normalized = raw_content.replace("\r\n", "\n").replace("\r", "\n").strip()
    normalized = unicodedata.normalize("NFC", normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _decoded_header(value):
    if not value:
        return ""
    try:
        return str(make_header(decode_header(str(value))))
    except (LookupError, UnicodeError, ValueError):
        return str(value)


def _address_header(value):
    if not value:
        return ""
    addresses = [address for _, address in getaddresses([_decoded_header(value)]) if address]
    return ", ".join(addresses)


def extract_metadata(raw_content):
    """Extract common RFC-style headers without requiring any particular header."""
    parsed = Parser(policy=default).parsestr(raw_content)
    sender = _address_header(parsed.get("From"))
    recipients = _address_header(parsed.get("To"))
    cc = _address_header(parsed.get("Cc"))
    subject = _decoded_header(parsed.get("Subject"))
    received_at = None
    date_header = parsed.get("Date")
    if date_header:
        try:
            received_at = parsedate_to_datetime(str(date_header))
            if timezone.is_naive(received_at):
                received_at = timezone.make_aware(received_at, timezone.get_current_timezone())
        except (TypeError, ValueError, OverflowError):
            received_at = None
    return {
        "sender": sender,
        "recipient": recipients,
        "cc": cc,
        "subject": subject[:998],
        "received_at": received_at or timezone.now(),
    }
