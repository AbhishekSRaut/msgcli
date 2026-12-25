"""Organising commands: mkdir, rename, move, copy, delete (to trash), restore."""
from __future__ import annotations

from typing import Any

import click

from msgcli.core.output import json_command
from msgcli.drive import connection, items


def register(cli: click.Group) -> None:
    for command in (mkdir, rename, move, copy, delete, restore):
        cli.add_command(command)


def _update(file_id: str, changes: dict[str, Any], **params: str) -> dict:
    response = connection.request("PATCH", f"/files/{file_id}", json=changes, params={"fields": items.FIELDS, **params})
    return items.describe(response.json())


@click.command(help="Create a folder. Example: drive mkdir Reports --folder Work")
@click.argument("name")
@click.option("--folder", help="Parent folder (id, link or name; default: My Drive).")
@json_command
def mkdir(name: str, folder: str | None) -> dict:
    body: dict[str, Any] = {"name": name, "mimeType": items.FOLDER}
    if folder:
        body["parents"] = [items.resolve(folder, folder=True)["id"]]
    return items.describe(connection.request("POST", "/files", json=body, params={"fields": items.FIELDS}).json())


@click.command(help="Rename a file or folder. Example: drive rename 'Old name.pdf' 'New name.pdf'")
@click.argument("file")
@click.argument("name")
@json_command
def rename(file: str, name: str) -> dict:
    return _update(items.resolve(file)["id"], {"name": name})


@click.command(help="Move a file or folder into another folder. Example: drive move report.pdf --to Reports")
@click.argument("file")
@click.option("--to", "target", required=True, help="Destination folder (id, link, name, or root).")
@json_command
def move(file: str, target: str) -> dict:
    item, dest = items.resolve(file), items.resolve(target, folder=True)["id"]
    old = [p for p in item.get("parents", []) if p != dest]
    if dest in item.get("parents", []) and not old:
        return items.describe(item)
    return _update(item["id"], {}, addParents=dest, removeParents=",".join(old))


@click.command(help="Make a copy of a file. Example: drive copy 'Invoice template' --name 'Invoice 12'")
@click.argument("file")
@click.option("--name", help="Name of the copy.")
@click.option("--folder", help="Folder for the copy (id, link or name).")
@json_command
def copy(file: str, name: str | None, folder: str | None) -> dict:
    body: dict[str, Any] = {"name": name} if name else {}
    if folder:
        body["parents"] = [items.resolve(folder, folder=True)["id"]]
    path = f"/files/{items.resolve(file)['id']}/copy"
    return items.describe(connection.request("POST", path, json=body, params={"fields": items.FIELDS}).json())


@click.command(help="Move files or folders (with everything inside) to the trash; Drive keeps them 30 days. Never "
                    "deletes permanently. Example: drive delete 'Old draft.docx'")
@click.argument("files", nargs=-1, required=True)
@json_command
def delete(files: tuple[str, ...]) -> list[dict]:
    found = [items.resolve(f) for f in files]  # every name must be clear before anything is trashed
    return [_update(item["id"], {"trashed": True}) for item in found]


@click.command(help="Bring a file or folder back from the trash. Example: drive restore 'Old draft.docx'")
@click.argument("file")
@json_command
def restore(file: str) -> dict:
    return _update(items.resolve(file, trashed=True)["id"], {"trashed": False})
