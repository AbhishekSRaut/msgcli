"""Account commands: sign in and status."""
from __future__ import annotations

import click

from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.drive import connection


def register(cli: click.Group) -> None:
    cli.add_command(login)
    cli.add_command(status)


@click.command(help="Sign in to Google Drive in the browser (the owner does this once). "
                    "Example: drive login --client client_secret.json")
@click.option("--client", "client_file", required=True, help="Google OAuth client file (Desktop app type).")
@click.option("--timeout", default=300, show_default=True, help="Seconds to wait for the browser sign-in.")
@json_command
def login(client_file: str, timeout: int) -> dict:
    connection.login(client_file, timeout)
    return _account()


def _account() -> dict:
    full = connection.has_full_access(connection.credentials())
    about = connection.request("GET", "/about", params={"fields": "user(emailAddress),storageQuota"}).json()
    quota = about.get("storageQuota", {})
    return {"logged_in": True, "account": about.get("user", {}).get("emailAddress"),
            "access": "full" if full else "only_files_made_by_this_app",
            "storage_used": int(quota.get("usage", 0)),
            "storage_limit": int(quota["limit"]) if quota.get("limit") else None}


@click.command(help="Check the Drive sign-in, its access level and storage (never fails). Example: drive status")
@json_command
def status() -> dict:
    try:
        return _account()
    except CliError as exc:
        return {"logged_in": False, "error": {"code": exc.code, "message": exc.message}}
