"""Reading commands: list, info, text, download."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import click

from msgcli.core.dates import parse_datetime
from msgcli.core.errors import CliError
from msgcli.core.files import unique_path
from msgcli.core.output import json_command
from msgcli.core.paths import downloads_dir
from msgcli.drive import connection, items

GOOGLE = "application/vnd.google-apps."
OFFICE = "application/vnd.openxmlformats-officedocument."
EXPORT_MIME = {
    "pdf": "application/pdf", "docx": OFFICE + "wordprocessingml.document",
    "xlsx": OFFICE + "spreadsheetml.sheet", "pptx": OFFICE + "presentationml.presentation",
    "txt": "text/plain", "csv": "text/csv", "md": "text/markdown", "png": "image/png",
}
DEFAULT_EXPORT = {"document": "docx", "spreadsheet": "xlsx", "presentation": "pptx", "drawing": "png"}
TEXT_EXPORT = {"document": "txt", "spreadsheet": "csv", "presentation": "txt"}
TYPE_QUERY = {
    "folder": f"mimeType = '{items.FOLDER}'", "document": f"mimeType = '{GOOGLE}document'",
    "spreadsheet": f"mimeType = '{GOOGLE}spreadsheet'", "presentation": f"mimeType = '{GOOGLE}presentation'",
    "pdf": "mimeType = 'application/pdf'", "image": "mimeType contains 'image/'",
    "video": "mimeType contains 'video/'", "audio": "mimeType contains 'audio/'",
}


def register(cli: click.Group) -> None:
    cli.add_command(list_files)
    cli.add_command(info)
    cli.add_command(text)
    cli.add_command(download)


@click.command("list", help="List or search files, newest first. Example: drive list --name invoice --type pdf")
@click.option("--folder", help="Only files directly inside this folder (id, link, name, or root).")
@click.option("--name", help="File name contains this.")
@click.option("--text", "full_text", help="File content or name contains this (Google orders the results).")
@click.option("--type", "kind", type=click.Choice(sorted(TYPE_QUERY)))
@click.option("--since", help="Changed on or after this ISO date (UTC if naive).")
@click.option("--shared-with-me", is_flag=True, help="Only files other people shared with the owner.")
@click.option("--trashed", is_flag=True, help="Look in the trash instead.")
@click.option("--limit", default=20, show_default=True, type=click.IntRange(1, 5000))
@json_command
def list_files(folder: str | None, name: str | None, full_text: str | None, kind: str | None, since: str | None,
               shared_with_me: bool, trashed: bool, limit: int) -> list[dict]:
    query = [f"trashed = {str(trashed).lower()}"]
    if folder:
        query.append(f"{items.quote(items.resolve(folder, folder=True)['id'])} in parents")
    if name:
        query.append(f"name contains {items.quote(name)}")
    if full_text:
        query.append(f"fullText contains {items.quote(full_text)}")
    if kind:
        query.append(TYPE_QUERY[kind])
    if since:
        query.append(f"modifiedTime >= '{parse_datetime(since).isoformat()}'")
    if shared_with_me:
        query.append("sharedWithMe = true")
    # Drive refuses a sort order together with a full-text search.
    order = None if full_text else "modifiedTime desc"
    return [items.describe(f) for f in items.search(" and ".join(query), limit, order)]


@click.command(help="Details of one file or folder. Example: drive info 'Budget 2026'")
@click.argument("file")
@json_command
def info(file: str) -> dict:
    return items.describe(items.resolve(file))


def _google_kind(item: dict[str, Any]) -> str | None:
    mime = item.get("mimeType", "")
    return mime[len(GOOGLE):] if mime.startswith(GOOGLE) else None


@click.command(help="Print the text of a Google Doc, Sheet (first tab, CSV), Slides or plain text file. "
                    "Example: drive text 'Meeting notes'")
@click.argument("file")
@click.option("--max-chars", default=50000, show_default=True, type=click.IntRange(1))
@json_command
def text(file: str, max_chars: int) -> dict:
    item = items.resolve(file)
    kind, mime = _google_kind(item), item.get("mimeType", "")
    if kind in TEXT_EXPORT:
        response = connection.request("GET", f"/files/{item['id']}/export",
                                      params={"mimeType": EXPORT_MIME[TEXT_EXPORT[kind]]})
    elif mime.startswith("text/") or mime in ("application/json", "application/xml"):
        response = connection.request("GET", f"/files/{item['id']}", params={"alt": "media"})
    else:
        raise CliError("no_text", f"{item['name']!r} is {mime}. Use: drive download {item['id']}")
    content = response.content.decode("utf-8-sig", errors="replace")
    return {"id": item["id"], "name": item["name"], "text": content[:max_chars], "chars": len(content),
            "truncated": len(content) > max_chars}


@click.command(help="Download files. Google Docs, Sheets and Slides are saved as Word, Excel and PowerPoint unless "
                    "--as says otherwise. Example: drive download 'Budget 2026' --as pdf")
@click.argument("files", nargs=-1, required=True)
@click.option("--as", "as_format", type=click.Choice(sorted(EXPORT_MIME)), help="Format for Google files only.")
@click.option("--out", "out_dir", help="Destination folder (default: data/drive/downloads).")
@json_command
def download(files: tuple[str, ...], as_format: str | None, out_dir: str | None) -> list[dict]:
    target_dir = Path(out_dir).expanduser() if out_dir else downloads_dir("drive")
    chosen = [items.resolve(f) for f in files]
    plans = [(item, *_download_plan(item, as_format)) for item in chosen]
    return [_save(item, path, params, name, target_dir) for item, path, params, name in plans]


def _download_plan(item: dict[str, Any], as_format: str | None) -> tuple[str, dict[str, str], str]:
    """(API path, parameters, local file name) for one file; fails before anything is downloaded."""
    kind, name = _google_kind(item), item["name"]
    if kind is None:
        if as_format:
            raise CliError("cannot_convert", f"{name!r} is not a Google file; download it without --as.")
        return f"/files/{item['id']}", {"alt": "media"}, name
    if kind not in DEFAULT_EXPORT:
        raise CliError("cannot_download", f"{name!r} is a Google {kind}, which has no file to download.")
    fmt = as_format or DEFAULT_EXPORT[kind]
    if not name.lower().endswith("." + fmt):
        name = f"{name}.{fmt}"
    return f"/files/{item['id']}/export", {"mimeType": EXPORT_MIME[fmt]}, name


def _save(item: dict[str, Any], path: str, params: dict[str, str], name: str, target_dir: Path) -> dict:
    import requests

    target_dir.mkdir(parents=True, exist_ok=True)
    partial = target_dir / f".{item['id']}.{os.getpid()}.part"
    try:
        with connection.request("GET", path, params=params, stream=True) as response, partial.open("wb") as handle:
            for chunk in response.iter_content(1 << 20):
                handle.write(chunk)
        dest = unique_path(target_dir, name)
        partial.rename(dest)
    except requests.RequestException as exc:
        raise CliError("network_error", f"The download of {name!r} was cut off. Try again.") from exc
    finally:
        partial.unlink(missing_ok=True)
    return {"id": item["id"], "name": item["name"], "path": str(dest), "size": dest.stat().st_size}
