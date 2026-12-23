"""Pure email parsing and construction helpers (stdlib only, no network)."""
from __future__ import annotations

import email.header
import email.message
import email.utils
import html as _html
import imaplib
import mimetypes
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable

_UID_RE = re.compile(rb"\bUID\s+(\d+)")
_THRID_RE = re.compile(rb"\bX-GM-THRID\s+(\d+)")
_LIST_LINE_RE = re.compile(rb'\([^)]*\)\s+(?:"(?:\\.|[^"\\])*"|NIL)\s+(.*)$')
_BLOCK_TAGS = frozenset({"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"})
_SKIP_TAGS = frozenset({"script", "style", "head"})


class _TextExtractor(HTMLParser):
    """Minimal HTML-to-text converter using only the standard library."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if low in _SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and low in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and low in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        raw = _html.unescape("".join(self._parts))
        lines = [" ".join(line.split()) for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


def html_to_text(markup: str) -> str:
    """Strip HTML tags and unescape entities to produce readable plain text."""
    parser = _TextExtractor()
    parser.feed(markup)
    parser.close()
    return parser.text()


def decode_header_value(raw: str | bytes | email.header.Header | None) -> str:
    """Decode an RFC 2047 email header value robustly across bad charsets."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        raw_str = raw.decode("utf-8", errors="replace")
    else:
        raw_str = str(raw)
    if not raw_str:
        return ""
    decoded_parts = email.header.decode_header(raw_str)
    try:
        return str(email.header.make_header(decoded_parts)).strip()
    except (LookupError, UnicodeDecodeError, ValueError):
        chunks: list[str] = []
        for part, charset in decoded_parts:
            if isinstance(part, bytes):
                try:
                    chunks.append(part.decode(charset or "utf-8", errors="replace"))
                except LookupError:
                    chunks.append(part.decode("utf-8", errors="replace"))
            else:
                chunks.append(part)
        return "".join(chunks).strip()


def _parse_date_iso(raw: str | None) -> str | None:
    if not raw:
        return None
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        return dt.isoformat() if dt is not None else None
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def _decode_part(part: email.message.Message) -> str:
    payload = part.get_payload(decode=True)
    if payload is None:
        raw = part.get_payload()
        return raw if isinstance(raw, str) else ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def _is_attachment_part(part: email.message.Message) -> bool:
    return (part.get_content_disposition() or "").lower() == "attachment" or bool(part.get_filename())


def _iter_parts(msg: email.message.Message) -> Iterable[email.message.Message]:
    """Yield leaf parts and message/rfc822 attachments without descending into attached emails."""
    if not msg.is_multipart():
        yield msg
        return
    for sub in msg.get_payload() or []:
        if not isinstance(sub, email.message.Message):
            continue
        if sub.get_content_type() == "message/rfc822":
            yield sub
        elif sub.is_multipart():
            yield from _iter_parts(sub)
        else:
            yield sub


def text_body(msg: email.message.Message) -> tuple[str, str | None]:
    """Return (plain_text, html_or_None). Falls back to tag-stripped HTML when no text/plain exists."""
    plain_parts: list[str] = []
    html_parts: list[str] = []
    for part in _iter_parts(msg):
        if _is_attachment_part(part):
            continue
        ctype = part.get_content_type()
        if ctype == "text/plain":
            plain_parts.append(_decode_part(part))
        elif ctype == "text/html":
            html_parts.append(_decode_part(part))
    html_text = "\n".join(html_parts) if html_parts else None
    if plain_parts:
        return "\n".join(plain_parts).strip(), html_text
    if html_text:
        return html_to_text(html_text), html_text
    return "", None


def part_bytes(part: email.message.Message) -> bytes:
    """Return the decoded bytes for an attachment part (including message/rfc822)."""
    if part.get_content_type() == "message/rfc822":
        payload = part.get_payload()
        if isinstance(payload, list) and payload and isinstance(payload[0], email.message.Message):
            return payload[0].as_bytes()
        if isinstance(payload, email.message.Message):
            return payload.as_bytes()
        return part.as_bytes()
    return part.get_payload(decode=True) or b""


def attachment_parts(msg: email.message.Message) -> list[tuple[dict, email.message.Message]]:
    """Return (metadata_dict, Message_part) pairs for every attachment or named inline part."""
    found: list[tuple[dict, email.message.Message]] = []
    for part in _iter_parts(msg):
        ctype = part.get_content_type()
        raw_name = part.get_filename()
        disp = (part.get_content_disposition() or "").lower()
        if not raw_name and disp != "attachment" and ctype != "message/rfc822":
            continue
        index = len(found)
        filename = decode_header_value(raw_name) if raw_name else (
            f"message_{index}.eml" if ctype == "message/rfc822" else f"attachment_{index}"
        )
        size = len(part_bytes(part))
        found.append(({"index": index, "filename": filename, "mime": ctype, "size": size}, part))
    return found


def attachments(msg: email.message.Message) -> list[dict]:
    """Return metadata for attachments (including named inline images and message/rfc822)."""
    return [meta for meta, _ in attachment_parts(msg)]


def summary(uid: str, msg: email.message.Message, flags: list[str], folder: str | None = None) -> dict:
    """Build a compact JSON summary dict for a message."""
    low_flags = {f.lower() for f in flags}
    plain, _ = text_body(msg)
    item: dict = {"uid": str(uid)}
    if folder is not None:
        item["folder"] = folder
    item.update({
        "message_id": decode_header_value(msg.get("Message-ID")) or None,
        "date": _parse_date_iso(msg.get("Date")),
        "from": decode_header_value(msg.get("From")),
        "to": decode_header_value(msg.get("To")),
        "cc": decode_header_value(msg.get("Cc")),
        "subject": decode_header_value(msg.get("Subject")),
        "unread": r"\seen" not in low_flags,
        "starred": r"\flagged" in low_flags,
        "has_attachments": bool(attachments(msg)),
        "snippet": " ".join(plain.split())[:200],
    })
    return item


def build_message(
    sender: str, to: Iterable[str], cc: Iterable[str], bcc: Iterable[str],
    subject: str, body: str, html: bool = False,
    attach_paths: Iterable[str | Path] = (),
    in_reply_to: str | None = None, references: str | None = None,
) -> email.message.EmailMessage:
    """Construct an EmailMessage. Bcc is intentionally NOT written as a header."""
    del bcc  # caller passes envelope recipients (to + cc + bcc) to smtp.send_message
    msg = email.message.EmailMessage()
    msg["From"] = sender
    to_list = [addr for addr in to if addr]
    cc_list = [addr for addr in cc if addr]
    if to_list:
        msg["To"] = ", ".join(to_list)
    if cc_list:
        msg["Cc"] = ", ".join(cc_list)
    msg["Subject"] = subject
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid()
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references

    if html:
        msg.set_content(html_to_text(body))
        msg.add_alternative(body, subtype="html")
    else:
        msg.set_content(body)

    for raw_path in attach_paths:
        path = Path(raw_path)
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)
    return msg


def parse_flags(meta: bytes) -> list[str]:
    """Decode IMAP FLAGS from a FETCH metadata line."""
    return [flag.decode("utf-8", errors="replace") for flag in imaplib.ParseFlags(meta)]


def parse_uid(meta: bytes) -> str | None:
    """Extract the numeric UID from an IMAP FETCH metadata line."""
    match = _UID_RE.search(meta)
    return match.group(1).decode("ascii") if match else None


def parse_thrid(meta: bytes) -> str | None:
    """Extract Gmail's X-GM-THRID from an IMAP FETCH metadata line."""
    match = _THRID_RE.search(meta)
    return match.group(1).decode("ascii") if match else None


def _unquote_imap(raw: bytes) -> str:
    text = raw.strip().decode("utf-8", errors="replace")
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        inner = text[1:-1]
        return inner.replace('\\"', '"').replace("\\\\", "\\")
    return text


def parse_folders(lines: list) -> list[str]:
    """Extract mailbox names from an imap.list() response (quoted or unquoted)."""
    names: list[str] = []
    for entry in lines:
        if isinstance(entry, tuple) and len(entry) >= 2:
            raw_name = entry[1]
            if isinstance(raw_name, bytes):
                names.append(raw_name.decode("utf-8", errors="replace"))
            continue
        if not isinstance(entry, bytes):
            continue
        match = _LIST_LINE_RE.match(entry)
        if match:
            names.append(_unquote_imap(match.group(1)))
    return names
