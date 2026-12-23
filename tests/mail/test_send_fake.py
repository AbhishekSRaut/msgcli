"""Send, reply, and forward tests using fake SMTP and IMAP context managers."""
from __future__ import annotations

import email.message
import json
from contextlib import contextmanager

from click.testing import CliRunner

from msgcli.mail import connection
from msgcli.mail.app import cli


class _FakeSmtp:
    def __init__(self) -> None:
        self.calls: list[tuple[email.message.Message, list[str]]] = []

    def send_message(self, msg: email.message.Message, to_addrs=None) -> None:
        self.calls.append((msg, list(to_addrs or [])))


class _FakeImap:
    def __init__(self, uid: str, raw: bytes) -> None:
        self.uid_val = uid
        self.raw = raw

    def select(self, mailbox: str, readonly: bool = True):
        return "OK", [b"1"]

    def uid(self, command: str, *args):
        if command.upper() == "FETCH":
            meta = f"1 (UID {self.uid_val} FLAGS (\\Seen) BODY[] {{{len(self.raw)}}})".encode("ascii")
            return "OK", [(meta, self.raw), b")"]
        return "NO", []


def _set_fake_creds(monkeypatch) -> None:
    monkeypatch.setenv("GMAIL_ADDRESS", "me@example.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")


def test_send_puts_bcc_in_envelope_not_headers(monkeypatch) -> None:
    _set_fake_creds(monkeypatch)
    fake_smtp = _FakeSmtp()

    @contextmanager
    def fake_smtp_cm():
        yield fake_smtp

    monkeypatch.setattr(connection, "smtp", fake_smtp_cm)
    runner = CliRunner()
    res = runner.invoke(
        cli,
        [
            "send",
            "--to", "alice@example.com",
            "--cc", "carol@example.com",
            "--bcc", "hidden@example.com",
            "--subject", "Hello",
            "Body text",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["ok"] is True
    assert data["data"]["sent"] is True
    assert len(fake_smtp.calls) == 1
    msg, to_addrs = fake_smtp.calls[0]
    assert "hidden@example.com" in to_addrs
    assert "alice@example.com" in to_addrs
    assert "carol@example.com" in to_addrs
    assert "Bcc" not in msg
    assert "hidden@example.com" not in msg.as_string()


def test_reply_avoids_double_re_and_sets_threading(monkeypatch) -> None:
    _set_fake_creds(monkeypatch)
    orig = email.message.EmailMessage()
    orig["From"] = "Alice <alice@example.com>"
    orig["To"] = "me@example.com, bob@example.com"
    orig["Cc"] = "carol@example.com"
    orig["Subject"] = "Re: Hi"
    orig["Date"] = "Mon, 01 Dec 2026 09:00:00 +0000"
    orig["Message-ID"] = "<orig-1@example.com>"
    orig["References"] = "<root@example.com>"
    orig.set_content("Original line 1\nOriginal line 2")

    fake_smtp = _FakeSmtp()
    fake_imap = _FakeImap("42", orig.as_bytes())

    @contextmanager
    def fake_smtp_cm():
        yield fake_smtp

    @contextmanager
    def fake_imap_cm():
        yield fake_imap

    monkeypatch.setattr(connection, "smtp", fake_smtp_cm)
    monkeypatch.setattr(connection, "imap", fake_imap_cm)

    runner = CliRunner()
    res = runner.invoke(cli, ["reply", "42", "Got it!", "--all"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload["ok"] is True
    assert payload["data"]["subject"] == "Re: Hi"

    assert len(fake_smtp.calls) == 1
    msg, to_addrs = fake_smtp.calls[0]
    assert msg["Subject"] == "Re: Hi"
    assert msg["In-Reply-To"] == "<orig-1@example.com>"
    assert msg["References"] == "<root@example.com> <orig-1@example.com>"
    assert "alice@example.com" in to_addrs
    assert "bob@example.com" in to_addrs
    assert "carol@example.com" in to_addrs
    assert "me@example.com" not in to_addrs
    body = msg.get_content()
    assert "> Original line 1" in body
    assert "> Original line 2" in body


def test_forward_attaches_original_rfc822(monkeypatch) -> None:
    _set_fake_creds(monkeypatch)
    orig = email.message.EmailMessage()
    orig["From"] = "Alice <alice@example.com>"
    orig["To"] = "me@example.com"
    orig["Subject"] = "Invoice"
    orig.set_content("Please find invoice.")

    fake_smtp = _FakeSmtp()
    fake_imap = _FakeImap("99", orig.as_bytes())

    @contextmanager
    def fake_smtp_cm():
        yield fake_smtp

    @contextmanager
    def fake_imap_cm():
        yield fake_imap

    monkeypatch.setattr(connection, "smtp", fake_smtp_cm)
    monkeypatch.setattr(connection, "imap", fake_imap_cm)

    runner = CliRunner()
    res = runner.invoke(cli, ["forward", "99", "--to", "bob@example.com", "FYI"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload["ok"] is True
    assert payload["data"]["subject"] == "Fwd: Invoice"

    msg, to_addrs = fake_smtp.calls[0]
    assert to_addrs == ["bob@example.com"]
    assert any(part.get_content_type() == "message/rfc822" for part in msg.walk())
