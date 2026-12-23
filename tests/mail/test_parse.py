"""Unit tests for pure email parsing and message construction helpers."""
from __future__ import annotations

import base64
import email.message
from pathlib import Path

from msgcli.mail import parse


def _b64_word(text: str, charset: str = "UTF-8") -> str:
    encoded = base64.b64encode(text.encode(charset)).decode("ascii")
    return f"=?{charset}?B?{encoded}?="


def test_decode_header_encoded_word_and_bad_charset() -> None:
    raw = f"{_b64_word('Héllo')} world {_b64_word('Café')}"
    assert parse.decode_header_value(raw) == "Héllo world Café"
    # Unknown charset must not raise
    bad = "=?x-no-such-charset?B?" + base64.b64encode(b"fallback").decode() + "?="
    assert "fallback" in parse.decode_header_value(bad)
    assert parse.decode_header_value(None) == ""


def test_summary_flags_unread_and_starred() -> None:
    msg = email.message.EmailMessage()
    msg["Message-ID"] = "<abc@example.com>"
    msg["Date"] = "Mon, 01 Dec 2026 10:30:00 +0000"
    msg["From"] = "Alice <alice@example.com>"
    msg["To"] = "bob@example.com"
    msg["Cc"] = "carol@example.com"
    msg["Subject"] = "Status update"
    msg.set_content("Hello   there\n\nline two")

    unread_starred = parse.summary("42", msg, [r"\Flagged"], folder="INBOX")
    assert unread_starred["uid"] == "42"
    assert unread_starred["folder"] == "INBOX"
    assert unread_starred["message_id"] == "<abc@example.com>"
    assert unread_starred["date"] == "2026-12-01T10:30:00+00:00"
    assert unread_starred["unread"] is True
    assert unread_starred["starred"] is True
    assert unread_starred["has_attachments"] is False
    assert unread_starred["snippet"] == "Hello there line two"

    read_unstarred = parse.summary("42", msg, [r"\Seen"])
    assert "folder" not in read_unstarred
    assert read_unstarred["unread"] is False
    assert read_unstarred["starred"] is False


def test_summary_bad_date_returns_none() -> None:
    msg = email.message.EmailMessage()
    msg["Date"] = "not a real date"
    msg.set_content("body")
    assert parse.summary("1", msg, [])["date"] is None


def test_text_body_plain_multipart_and_html_only() -> None:
    plain_msg = email.message.EmailMessage()
    plain_msg.set_content("Just plain text.")
    assert parse.text_body(plain_msg) == ("Just plain text.", None)

    alt_msg = email.message.EmailMessage()
    alt_msg.set_content("Plain version.")
    alt_msg.add_alternative("<p><b>HTML</b> version</p>", subtype="html")
    plain, html_part = parse.text_body(alt_msg)
    assert plain == "Plain version."
    assert html_part is not None and "<b>HTML</b>" in html_part

    html_msg = email.message.EmailMessage()
    html_msg.set_content(
        "<html><head><style>.x{}</style></head><body>"
        "<p>Hello &amp; welcome</p><br><div>Price &lt; 10 &copy; 2026</div>"
        "<script>alert(1)</script></body></html>",
        subtype="html",
    )
    plain_from_html, raw_html = parse.text_body(html_msg)
    assert raw_html is not None
    assert "Hello & welcome" in plain_from_html
    assert "Price < 10 © 2026" in plain_from_html
    assert "<p>" not in plain_from_html
    assert "alert(1)" not in plain_from_html


def test_attachments_listing_includes_inline_named_image() -> None:
    msg = email.message.EmailMessage()
    msg.set_content("See attached.")
    msg.add_related(b"png-bytes", maintype="image", subtype="png", cid="<img1>", filename="logo.png")
    msg.add_attachment(b"pdf-bytes", maintype="application", subtype="pdf", filename="report.pdf")

    items = parse.attachments(msg)
    assert len(items) == 2
    assert items[0] == {"index": 0, "filename": "logo.png", "mime": "image/png", "size": 9}
    assert items[1] == {"index": 1, "filename": "report.pdf", "mime": "application/pdf", "size": 9}
    assert parse.summary("7", msg, [])["has_attachments"] is True


def test_build_message_with_attachment_no_bcc_header_and_threading(tmp_path: Path) -> None:
    note = tmp_path / "note.txt"
    note.write_text("hello file", encoding="utf-8")

    msg = parse.build_message(
        sender="me@example.com",
        to=["alice@example.com"],
        cc=["carol@example.com"],
        bcc=["secret@example.com"],
        subject="Quarterly report",
        body="Please review.",
        html=False,
        attach_paths=[note],
        in_reply_to="<orig@example.com>",
        references="<root@example.com> <orig@example.com>",
    )
    assert msg["From"] == "me@example.com"
    assert msg["To"] == "alice@example.com"
    assert msg["Cc"] == "carol@example.com"
    assert "Bcc" not in msg
    assert "secret@example.com" not in msg.as_string()
    assert msg["In-Reply-To"] == "<orig@example.com>"
    assert msg["References"] == "<root@example.com> <orig@example.com>"

    attached = parse.attachments(msg)
    assert len(attached) == 1
    assert attached[0]["filename"] == "note.txt"
    assert attached[0]["mime"] == "text/plain"
    assert attached[0]["size"] == len(b"hello file")


def test_parse_folders_quoted_and_unquoted() -> None:
    raw = [
        rb'(\HasNoChildren) "/" "INBOX"',
        rb'(\HasNoChildren \Sent) "/" "[Gmail]/Sent Mail"',
        rb'(\HasNoChildren) "/" Work',
    ]
    assert parse.parse_folders(raw) == ["INBOX", "[Gmail]/Sent Mail", "Work"]
