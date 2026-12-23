"""Gmail IMAP/SMTP connections, folder aliases, and app-password credentials."""
from __future__ import annotations

import imaplib
import smtplib
from contextlib import contextmanager
from typing import Iterator

from msgcli.core.errors import CliError
from msgcli.core.paths import env

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
TIMEOUT = 30

FOLDER_ALIASES: dict[str, str] = {
    "inbox": "INBOX",
    "sent": "[Gmail]/Sent Mail",
    "all": "[Gmail]/All Mail",
    "trash": "[Gmail]/Trash",
    "spam": "[Gmail]/Spam",
    "drafts": "[Gmail]/Drafts",
    "starred": "[Gmail]/Starred",
    "important": "[Gmail]/Important",
}

_AUTH_HINT = (
    "Use a Gmail App Password (requires 2-Step Verification turned on), "
    "not your normal Google password."
)


def resolve_folder(folder: str) -> str:
    """Resolve a folder alias (case-insensitive) or return the name as given."""
    return FOLDER_ALIASES.get(folder.lower(), folder)


def quote_folder(folder: str) -> str:
    """Quote an IMAP mailbox name safely (handles spaces and brackets)."""
    escaped = folder.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def credentials() -> tuple[str, str]:
    """Return (gmail_address, app_password_without_spaces) from env vars."""
    address = (env("GMAIL_ADDRESS") or "").strip()
    raw_password = env("GMAIL_APP_PASSWORD") or ""
    password = "".join(raw_password.split())
    if not address or not password:
        raise CliError(
            "missing_mail_credentials",
            "Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD: run .venv\\Scripts\\python scripts\\setup_email.py",
        )
    return address, password


@contextmanager
def imap() -> Iterator[imaplib.IMAP4_SSL]:
    """Authenticated IMAP4_SSL session to Gmail; logs out cleanly on exit."""
    address, password = credentials()
    conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, timeout=TIMEOUT)
    try:
        try:
            conn.login(address, password)
        except imaplib.IMAP4.error as exc:
            raise CliError("mail_auth_failed", f"Gmail IMAP login failed. {_AUTH_HINT}") from exc
        yield conn
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001 - best-effort disconnect
            pass


@contextmanager
def smtp() -> Iterator[smtplib.SMTP_SSL]:
    """Authenticated SMTP_SSL session to Gmail; quits cleanly on exit."""
    address, password = credentials()
    conn = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=TIMEOUT)
    try:
        try:
            conn.login(address, password)
        except (smtplib.SMTPAuthenticationError, smtplib.SMTPException) as exc:
            raise CliError("mail_auth_failed", f"Gmail SMTP login failed. {_AUTH_HINT}") from exc
        yield conn
    finally:
        try:
            conn.quit()
        except Exception:  # noqa: BLE001 - best-effort disconnect
            pass


def select(conn: imaplib.IMAP4_SSL, folder: str, readonly: bool = True) -> tuple[str, int]:
    """Resolve alias, quote, and SELECT a Gmail folder. Returns (resolved_name, message_count)."""
    resolved = resolve_folder(folder)
    status, data = conn.select(quote_folder(resolved), readonly=readonly)
    if status != "OK":
        raise CliError("folder_not_found", f"Folder not found or could not be opened: {folder} ({resolved})")
    count = 0
    if data and data[0]:
        try:
            count = int(data[0])
        except ValueError:
            count = 0
    return resolved, count
