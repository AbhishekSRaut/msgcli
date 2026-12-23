"""Read-only Gmail commands: status, folders, list, unread, read, thread."""
from __future__ import annotations

import email
import email.message
import imaplib

import click

from msgcli.core.dates import parse_datetime
from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.core.paths import env
from msgcli.mail import connection, parse

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def register(cli: click.Group) -> None:
    cli.add_command(status)
    cli.add_command(folders)
    cli.add_command(list_cmd)
    cli.add_command(unread)
    cli.add_command(read)
    cli.add_command(thread)


def _imap_date(iso_text: str) -> str:
    dt = parse_datetime(iso_text)
    return f"{dt.day:02d}-{_MONTHS[dt.month - 1]}-{dt.year}"


def _imap_quote(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _fetch_messages(
    conn: imaplib.IMAP4_SSL,
    uids: list[str],
    folder: str,
) -> list[tuple[str, list[str], email.message.Message]]:
    """Fetch (uid, flags, Message) using BODY.PEEK[] so nothing is marked as read."""
    if not uids:
        return []
    status_code, data = conn.uid("FETCH", ",".join(uids), "(UID FLAGS BODY.PEEK[])")
    if status_code != "OK":
        raise CliError("imap_error", f"Failed to fetch messages from {folder}.")
    results: list[tuple[str, list[str], email.message.Message]] = []
    for item in data or []:
        if not isinstance(item, tuple) or len(item) < 2:
            continue
        meta, raw = item[0], item[1]
        if not isinstance(meta, bytes) or not isinstance(raw, bytes):
            continue
        uid = parse.parse_uid(meta) or ""
        flags = parse.parse_flags(meta)
        msg = email.message_from_bytes(raw)
        results.append((uid, flags, msg))
    return results


def fetch_one(
    conn: imaplib.IMAP4_SSL,
    uid: str,
    folder: str,
    readonly: bool = True,
) -> tuple[str, list[str], email.message.Message]:
    """Select folder and fetch one message by UID using BODY.PEEK[]."""
    resolved, _ = connection.select(conn, folder, readonly=readonly)
    items = _fetch_messages(conn, [str(uid)], resolved)
    if not items:
        raise CliError("message_not_found", f"No message with UID {uid} in {resolved}.")
    _, flags, msg = items[0]
    return resolved, flags, msg


def _search_uids(conn: imaplib.IMAP4_SSL, criteria: list[str]) -> list[str]:
    args = criteria or ["ALL"]
    status_code, data = conn.uid("SEARCH", None, *args)
    if status_code != "OK":
        raise CliError("imap_error", "IMAP search failed.")
    if not data or not data[0]:
        return []
    return data[0].decode("ascii", errors="replace").split()


def _list_messages(
    folder: str,
    limit: int,
    unread_only: bool,
    from_addr: str | None,
    to_addr: str | None,
    subject: str | None,
    since: str | None,
    before: str | None,
    query: str | None,
) -> list[dict]:
    criteria: list[str] = []
    if unread_only:
        criteria.append("UNSEEN")
    if from_addr:
        criteria += ["FROM", _imap_quote(from_addr)]
    if to_addr:
        criteria += ["TO", _imap_quote(to_addr)]
    if subject:
        criteria += ["SUBJECT", _imap_quote(subject)]
    if since:
        criteria += ["SINCE", _imap_date(since)]
    if before:
        criteria += ["BEFORE", _imap_date(before)]
    if query:
        criteria += ["X-GM-RAW", _imap_quote(query)]

    if limit <= 0:
        return []

    with connection.imap() as conn:
        resolved, _ = connection.select(conn, folder, readonly=True)
        uids = _search_uids(conn, criteria)
        if not uids:
            return []
        newest = uids[-limit:]
        fetched = _fetch_messages(conn, newest, resolved)
    fetched.sort(key=lambda row: int(row[0]) if row[0].isdigit() else 0, reverse=True)
    return [parse.summary(uid, msg, flags, folder=resolved) for uid, flags, msg in fetched]


@click.command(help="Check Gmail credentials and inbox counts (never fails). Example: mail status")
@json_command
def status() -> dict:
    address = (env("GMAIL_ADDRESS") or "").strip() or None
    try:
        address, _ = connection.credentials()
        with connection.imap() as conn:
            _, total = connection.select(conn, "INBOX", readonly=True)
            unread_uids = _search_uids(conn, ["UNSEEN"])
        return {
            "address": address,
            "logged_in": True,
            "inbox_total": total,
            "inbox_unread": len(unread_uids),
        }
    except CliError as exc:
        return {"address": address, "logged_in": False, "code": exc.code, "message": exc.message}
    except Exception as exc:  # noqa: BLE001 - status must report problems without crashing
        return {"address": address, "logged_in": False, "code": type(exc).__name__, "message": str(exc)}


@click.command(help="List Gmail folders (mailboxes). Example: mail folders")
@json_command
def folders() -> list[str]:
    with connection.imap() as conn:
        status_code, data = conn.list()
    if status_code != "OK":
        raise CliError("imap_error", "Failed to list Gmail folders.")
    return parse.parse_folders(data or [])


@click.command(
    "list",
    help=(
        "List messages newest first without marking them as read. "
        "Example: mail list --folder inbox --unread --limit 10"
    ),
)
@click.option("--folder", default="inbox", show_default=True, help="Folder name or alias (inbox/sent/all/trash/spam/drafts/starred/important).")
@click.option("--limit", default=20, show_default=True, type=int, help="Maximum number of newest messages to return.")
@click.option("--unread", is_flag=True, help="Only include unread messages.")
@click.option("--from", "from_addr", help="Filter by sender address or name.")
@click.option("--to", "to_addr", help="Filter by recipient address or name.")
@click.option("--subject", help="Filter by substring in subject.")
@click.option("--since", help="Only messages on/after this ISO date (e.g. 2026-12-01).")
@click.option("--before", help="Only messages before this ISO date (e.g. 2026-12-20).")
@click.option("--query", help="Gmail search query via X-GM-RAW (e.g. 'has:attachment newer_than:7d').")
@json_command
def list_cmd(
    folder: str,
    limit: int,
    unread: bool,
    from_addr: str | None,
    to_addr: str | None,
    subject: str | None,
    since: str | None,
    before: str | None,
    query: str | None,
) -> list[dict]:
    return _list_messages(folder, limit, unread, from_addr, to_addr, subject, since, before, query)


@click.command(help="List unread messages in the inbox. Example: mail unread --limit 20")
@click.option("--limit", default=20, show_default=True, type=int, help="Maximum number of unread messages to return.")
@json_command
def unread(limit: int) -> list[dict]:
    return _list_messages("inbox", limit, True, None, None, None, None, None, None)


@click.command(
    help=(
        "Read one message by UID (does not mark as read unless --mark-read is set). "
        "Example: mail read 12345 --folder inbox --html"
    ),
)
@click.argument("uid")
@click.option("--folder", default="inbox", show_default=True, help="Folder name or alias.")
@click.option("--mark-read", is_flag=True, help="Mark the message as read (\\Seen).")
@click.option("--html", "include_html", is_flag=True, help="Include the raw HTML body in the output.")
@json_command
def read(uid: str, folder: str, mark_read: bool, include_html: bool) -> dict:
    with connection.imap() as conn:
        resolved, flags, msg = fetch_one(conn, uid, folder, readonly=not mark_read)
        if mark_read:
            status_code, _ = conn.uid("STORE", str(uid), "+FLAGS", r"(\Seen)")
            if status_code == "OK" and not any(f.lower() == r"\seen" for f in flags):
                flags = list(flags) + [r"\Seen"]
    plain, html_body = parse.text_body(msg)
    result = parse.summary(uid, msg, flags, folder=resolved)
    result["reply_to"] = parse.decode_header_value(msg.get("Reply-To"))
    result["body"] = plain
    if include_html:
        result["html"] = html_body
    result["attachments"] = parse.attachments(msg)
    return result


@click.command(
    help=(
        "Fetch all messages in a Gmail thread (oldest first) via X-GM-THRID. "
        "Example: mail thread 12345 --folder inbox"
    ),
)
@click.argument("uid")
@click.option("--folder", default="inbox", show_default=True, help="Folder where UID lives.")
@json_command
def thread(uid: str, folder: str) -> list[dict]:
    with connection.imap() as conn:
        resolved, _ = connection.select(conn, folder, readonly=True)
        status_code, data = conn.uid("FETCH", str(uid), "(UID X-GM-THRID)")
        if status_code != "OK":
            raise CliError("imap_error", f"Failed to look up thread for UID {uid} in {resolved}.")
        thrid = None
        for item in data or []:
            meta = item[0] if isinstance(item, tuple) else item
            if isinstance(meta, bytes):
                thrid = parse.parse_thrid(meta)
                if thrid:
                    break
        if not thrid:
            raise CliError("thread_not_found", f"Could not find Gmail thread ID for UID {uid} in {resolved}.")
        all_folder, _ = connection.select(conn, "all", readonly=True)
        uids = _search_uids(conn, ["X-GM-THRID", thrid])
        fetched = _fetch_messages(conn, uids, all_folder)
    fetched.sort(key=lambda row: int(row[0]) if row[0].isdigit() else 0)
    results: list[dict] = []
    for msg_uid, flags, msg in fetched:
        plain, _ = parse.text_body(msg)
        entry = parse.summary(msg_uid, msg, flags, folder=all_folder)
        entry["reply_to"] = parse.decode_header_value(msg.get("Reply-To"))
        entry["body"] = plain
        entry["attachments"] = parse.attachments(msg)
        results.append(entry)
    return results
