"""Mailbox management commands: download, mark, move, archive, delete."""
from __future__ import annotations

from pathlib import Path

import click

from msgcli.core.errors import CliError
from msgcli.core.files import safe_name, unique_path
from msgcli.core.output import json_command
from msgcli.core.paths import downloads_dir
from msgcli.mail import connection, parse
from msgcli.mail.cmd_read import fetch_one


def register(cli: click.Group) -> None:
    cli.add_command(download)
    cli.add_command(mark)
    cli.add_command(move)
    cli.add_command(archive)
    cli.add_command(delete)


def _supports_move(conn) -> bool:
    caps = getattr(conn, "capabilities", ()) or ()
    return any(str(c.decode() if isinstance(c, bytes) else c).upper() == "MOVE" for c in caps)


def _move_uids(uids: tuple[str, ...], folder: str, target: str) -> dict:
    uid_set = ",".join(str(u) for u in uids)
    dest = connection.resolve_folder(target)
    quoted_dest = connection.quote_folder(dest)
    with connection.imap() as conn:
        src, _ = connection.select(conn, folder, readonly=False)
        if _supports_move(conn):
            status_code, _ = conn.uid("MOVE", uid_set, quoted_dest)
            if status_code != "OK":
                raise CliError("folder_not_found", f"Could not move messages to {target} ({dest}).")
        else:
            status_code, _ = conn.uid("COPY", uid_set, quoted_dest)
            if status_code != "OK":
                raise CliError("folder_not_found", f"Could not copy messages to {target} ({dest}).")
            store_status, _ = conn.uid("STORE", uid_set, "+FLAGS", r"(\Deleted)")
            if store_status != "OK":
                raise CliError("imap_error", f"Copied to {dest} but failed to flag originals deleted.")
            conn.expunge()
    return {"from": src, "to": dest, "uids": list(uids)}


@click.command(
    help=(
        "Download attachments from a message by UID. Saves all unless --index is given. "
        "Example: mail download 12345 --folder inbox --index 0"
    ),
)
@click.argument("uid")
@click.option("--folder", default="inbox", show_default=True, help="Folder where UID lives.")
@click.option("--index", "indexes", multiple=True, type=int, help="Attachment index from 'mail read' (repeat for multiple).")
@click.option("--out", "out_dir", help="Destination directory (default: data/mail/downloads/<subject>_<uid>).")
@json_command
def download(uid: str, folder: str, indexes: tuple[int, ...], out_dir: str | None) -> list[dict]:
    with connection.imap() as conn:
        _, _, msg = fetch_one(conn, uid, folder, readonly=True)
    items = parse.attachment_parts(msg)
    if not items:
        raise CliError("no_attachments", f"Message UID {uid} has no attachments.")

    if indexes:
        wanted = set(indexes)
        selected = [(meta, part) for meta, part in items if meta["index"] in wanted]
        if not selected:
            raise CliError("attachment_not_found", f"No matching attachment index(es) {sorted(wanted)} on UID {uid}.")
    else:
        selected = items

    subject = parse.decode_header_value(msg.get("Subject"))
    target_dir = (
        Path(out_dir).expanduser()
        if out_dir
        else downloads_dir("mail") / safe_name(f"{subject[:60]}_{uid}")
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    saved: list[dict] = []
    for meta, part in selected:
        data = parse.part_bytes(part)
        dest = unique_path(target_dir, meta["filename"])
        dest.write_bytes(data)
        saved.append({
            "index": meta["index"],
            "filename": meta["filename"],
            "path": str(dest),
            "size": len(data),
        })
    return saved


@click.command(
    help=(
        "Update read/star flags on one or more UIDs (specify exactly one flag). "
        "Example: mail mark 12345 12346 --read"
    ),
)
@click.argument("uids", nargs=-1, required=True)
@click.option("--folder", default="inbox", show_default=True, help="Folder where UIDs live.")
@click.option("--read", "do_read", is_flag=True, help="Mark as read (+\\Seen).")
@click.option("--unread", "do_unread", is_flag=True, help="Mark as unread (-\\Seen).")
@click.option("--star", "do_star", is_flag=True, help="Star (+\\Flagged).")
@click.option("--unstar", "do_unstar", is_flag=True, help="Remove star (-\\Flagged).")
@json_command
def mark(
    uids: tuple[str, ...],
    folder: str,
    do_read: bool,
    do_unread: bool,
    do_star: bool,
    do_unstar: bool,
) -> dict:
    actions = [
        (do_read, "read", "+FLAGS", r"(\Seen)"),
        (do_unread, "unread", "-FLAGS", r"(\Seen)"),
        (do_star, "star", "+FLAGS", r"(\Flagged)"),
        (do_unstar, "unstar", "-FLAGS", r"(\Flagged)"),
    ]
    chosen = [a for a in actions if a[0]]
    if len(chosen) != 1:
        raise CliError("bad_flag", "Specify exactly one of --read, --unread, --star, or --unstar.")
    _, action_name, op, flag = chosen[0]

    with connection.imap() as conn:
        resolved, _ = connection.select(conn, folder, readonly=False)
        status_code, _ = conn.uid("STORE", ",".join(uids), op, flag)
        if status_code != "OK":
            raise CliError("imap_error", f"Failed to update flags on {list(uids)} in {resolved}.")
    return {"folder": resolved, "uids": list(uids), "action": action_name}


@click.command(
    help=(
        "Move one or more UIDs to another folder (aliases accepted). "
        "Example: mail move 12345 --to all"
    ),
)
@click.argument("uids", nargs=-1, required=True)
@click.option("--to", "target", required=True, help="Destination folder name or alias.")
@click.option("--folder", default="inbox", show_default=True, help="Source folder name or alias.")
@json_command
def move(uids: tuple[str, ...], target: str, folder: str) -> dict:
    return _move_uids(uids, folder, target)


@click.command(
    help=(
        "Archive one or more messages (moves them to [Gmail]/All Mail). "
        "Example: mail archive 12345 12346"
    ),
)
@click.argument("uids", nargs=-1, required=True)
@click.option("--folder", default="inbox", show_default=True, help="Source folder name or alias.")
@json_command
def archive(uids: tuple[str, ...], folder: str) -> dict:
    return _move_uids(uids, folder, "all")


@click.command(
    help=(
        "Move one or more messages to [Gmail]/Trash (recoverable for 30 days; never expunges permanently). "
        "Example: mail delete 12345 --folder inbox"
    ),
)
@click.argument("uids", nargs=-1, required=True)
@click.option("--folder", default="inbox", show_default=True, help="Source folder name or alias.")
@json_command
def delete(uids: tuple[str, ...], folder: str) -> dict:
    return _move_uids(uids, folder, "trash")
