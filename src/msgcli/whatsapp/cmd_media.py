"""Media commands: download received files, profile pictures, change own profile."""
from __future__ import annotations

import click

from msgcli.core.dates import epoch
from msgcli.core.output import json_command
from msgcli.whatsapp.rpc_client import call


def register(cli: click.Group) -> None:
    for command in (download, download_all, profile_photo, set_profile):
        cli.add_command(command)


@click.command(help="Download the media of messages. Default folder: data/whatsapp/downloads/<chat>/. "
                    "Example: wa download 919876543210 3EB0C431D5A3B2F")
@click.argument("chat")
@click.argument("message_ids", nargs=-1, required=True)
@click.option("--out", help="Folder to save into.")
@json_command
def download(chat: str, message_ids: tuple[str, ...], out: str | None) -> list:
    return call("download", {"chat": chat, "ids": list(message_ids), "out": out})


@click.command("download-all", help="Download every stored media message of a chat. "
                                    "Example: wa download-all 'Family' --type image --since 2026-12-01")
@click.argument("chat")
@click.option("--limit", default=100, show_default=True, help="How many recent media messages to look at.")
@click.option("--type", "kind", default="any", show_default=True,
              type=click.Choice(["any", "image", "video", "audio", "voice", "document", "sticker", "video_note"]))
@click.option("--since")
@click.option("--out")
@json_command
def download_all(chat: str, limit: int, kind: str, since: str | None, out: str | None) -> dict:
    return call("download_all", {"chat": chat, "limit": limit, "kind": kind, "after": epoch(since), "out": out})


@click.command("profile-photo", help="Download a user's or group's profile picture.")
@click.argument("chat")
@click.option("--out")
@json_command
def profile_photo(chat: str, out: str | None) -> dict:
    return call("profile_picture", {"chat": chat, "out": out})


@click.command("set-profile", help="Change your own WhatsApp name and/or profile photo.")
@click.option("--name")
@click.option("--photo", help="Path to a JPEG image.")
@json_command
def set_profile(name: str | None, photo: str | None) -> dict:
    return call("set_profile", {"name": name, "photo": photo})
