"""Sharing commands: who has access, give access, take it away."""
from __future__ import annotations

from typing import Any

import click

from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.drive import connection, items

_FIELDS = "id,type,role,emailAddress,domain"


def register(cli: click.Group) -> None:
    for command in (access, share, unshare):
        cli.add_command(command)


def _permissions(file_id: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    params = {"fields": f"nextPageToken,permissions({_FIELDS})", "pageSize": "100"}
    while True:
        page = connection.request("GET", f"/files/{file_id}/permissions", params=params).json()
        found += page.get("permissions", [])
        if not page.get("nextPageToken"):
            return found
        params["pageToken"] = page["nextPageToken"]


def _describe(permission: dict[str, Any]) -> dict[str, Any]:
    return {"who": permission.get("emailAddress") or permission.get("domain") or permission["type"],
            "type": permission["type"], "role": permission["role"]}


def _check_target(emails: tuple[str, ...], anyone: bool) -> None:
    if bool(emails) == anyone:
        raise CliError("bad_share_target", "Give either --with EMAIL (repeatable) or --anyone.")


@click.command(help="Show who can open a file or folder. Example: drive access report.pdf")
@click.argument("file")
@json_command
def access(file: str) -> dict:
    item = items.resolve(file)
    return {"id": item["id"], "name": item["name"], "link": item.get("webViewLink"),
            "access": [_describe(p) for p in _permissions(item["id"])]}


@click.command(help="Give people access to a file or folder. --anyone lets everybody who has the link open it. No "
                    "email is sent unless --notify. Example: drive share report.pdf --with ravi@example.com")
@click.argument("file")
@click.option("--with", "emails", multiple=True, help="Email address (repeat for several people).")
@click.option("--anyone", is_flag=True, help="Everybody with the link.")
@click.option("--role", type=click.Choice(["reader", "commenter", "writer"]), default="reader", show_default=True)
@click.option("--notify", is_flag=True, help="Let Google email the people you add.")
@json_command
def share(file: str, emails: tuple[str, ...], anyone: bool, role: str, notify: bool) -> dict:
    _check_target(emails, anyone)
    item = items.resolve(file)
    targets = [{"type": "anyone"}] if anyone else [{"type": "user", "emailAddress": e} for e in emails]
    for target in targets:
        params = {"fields": _FIELDS}
        if not anyone:
            params["sendNotificationEmail"] = str(notify).lower()
        connection.request("POST", f"/files/{item['id']}/permissions", json={**target, "role": role}, params=params)
    return {"id": item["id"], "name": item["name"], "link": item.get("webViewLink"),
            "access": [_describe(p) for p in _permissions(item["id"])]}


@click.command(help="Take access away again. Example: drive unshare report.pdf --with ravi@example.com")
@click.argument("file")
@click.option("--with", "emails", multiple=True, help="Email address (repeat for several people).")
@click.option("--anyone", is_flag=True, help="Turn off access for everybody with the link.")
@json_command
def unshare(file: str, emails: tuple[str, ...], anyone: bool) -> dict:
    _check_target(emails, anyone)
    item = items.resolve(file)
    wanted = {e.lower() for e in emails}
    current = _permissions(item["id"])
    chosen = [p for p in current if (p["type"] == "anyone" if anyone
                                     else (p.get("emailAddress") or "").lower() in wanted)]
    missing = wanted - {(p.get("emailAddress") or "").lower() for p in chosen}
    if missing or not chosen:
        raise CliError("not_shared", f"Not shared with: {', '.join(sorted(missing)) or 'anyone with the link'}")
    if any(p["role"] == "owner" for p in chosen):
        raise CliError("bad_share_target", "The owner's access cannot be removed.")
    for permission in chosen:
        connection.request("DELETE", f"/files/{item['id']}/permissions/{permission['id']}")
    return {"id": item["id"], "name": item["name"], "access": [_describe(p) for p in _permissions(item["id"])]}
