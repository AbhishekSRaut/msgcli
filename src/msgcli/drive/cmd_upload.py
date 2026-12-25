"""Upload commands: send local files to Drive, or replace a Drive file's content."""
from __future__ import annotations

from typing import Any

import click

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file
from msgcli.core.output import json_command
from msgcli.drive import items
from msgcli.drive.transfer import send_file

CONVERT = {
    ".docx": "document", ".doc": "document", ".txt": "document", ".md": "document", ".html": "document",
    ".xlsx": "spreadsheet", ".xls": "spreadsheet", ".csv": "spreadsheet",
    ".pptx": "presentation", ".ppt": "presentation",
}


def register(cli: click.Group) -> None:
    cli.add_command(upload)
    cli.add_command(replace)


@click.command(help="Upload files. Always makes new files, even if the name exists. "
                    "If a big upload is cut off, run the same command again to continue it. "
                    "Example: drive upload report.pdf --folder Reports")
@click.argument("paths", nargs=-1, required=True)
@click.option("--folder", help="Destination folder (id, link or name; default: My Drive).")
@click.option("--name", help="Name in Drive (one file only).")
@click.option("--convert", is_flag=True, help="Turn Word, Excel, PowerPoint, text or CSV into a Google file.")
@json_command
def upload(paths: tuple[str, ...], folder: str | None, name: str | None, convert: bool) -> list[dict]:
    files = [existing_file(p) for p in paths]
    if name and len(files) > 1:
        raise CliError("bad_name", "--name works with one file only.")
    if convert:
        bad = [f.name for f in files if f.suffix.lower() not in CONVERT]
        if bad:
            raise CliError("cannot_convert", f"No Google format for: {', '.join(bad)}")
    parent = items.resolve(folder, folder=True)["id"] if folder else None
    sent = []
    for file in files:
        metadata: dict[str, Any] = {"name": name or (file.stem if convert else file.name)}
        if parent:
            metadata["parents"] = [parent]
        if convert:
            metadata["mimeType"] = "application/vnd.google-apps." + CONVERT[file.suffix.lower()]
        sent.append(items.describe(send_file(file, metadata)))
    return sent


@click.command(help="Replace a Drive file's content with a local file; its id, link and sharing stay the same. "
                    "Example: drive replace 1AbCdEfGhIjKlMnOp report.pdf")
@click.argument("file")
@click.argument("path")
@json_command
def replace(file: str, path: str) -> dict:
    local = existing_file(path)
    item = items.resolve(file)
    if item.get("mimeType") == items.FOLDER:
        raise CliError("is_folder", f"{item['name']!r} is a folder.")
    return items.describe(send_file(local, {}, item["id"]))
