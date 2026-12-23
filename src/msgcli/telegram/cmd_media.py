"""Media download and profile photo/info commands."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import click
from telethon import TelegramClient, functions, utils

from msgcli.core.dates import parse_datetime
from msgcli.core.errors import CliError
from msgcli.core.files import existing_file, safe_name, unique_path
from msgcli.core.output import json_command
from msgcli.core.paths import downloads_dir
from msgcli.telegram import connection, peers, serialize




def _target_dir(entity: Any, out: str | None) -> Path:
    if out:
        folder = Path(out).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        return folder
    label = f"{utils.get_display_name(entity)}_{peers.peer_id(entity)}"
    folder = downloads_dir("telegram") / safe_name(label)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _media_matches(msg: Any, media_type: str) -> bool:
    if not msg.media:
        return False
    if media_type == "any":
        return True
    if media_type == "photo":
        return bool(msg.photo)
    if media_type == "video":
        return bool(msg.video)
    if media_type == "audio":
        return bool(msg.audio)
    if media_type == "voice":
        return bool(msg.voice)
    if media_type == "document":
        return bool(msg.document and not (msg.photo or msg.video or msg.audio or msg.voice))
    return False


async def _download_message(client: TelegramClient, msg: Any, folder: Path) -> dict:
    file_meta = msg.file
    fallback = f"{msg.id}{file_meta.ext}" if (file_meta and file_meta.ext) else str(msg.id)
    name = (file_meta.name if file_meta else None) or fallback
    target = unique_path(folder, name)
    path = await client.download_media(msg, file=str(target))
    size = Path(path).stat().st_size if (path and Path(path).exists()) else (file_meta.size if file_meta else None)
    return {
        "id": msg.id,
        "path": str(path) if path else None,
        "size": size,
        "media": serialize.media_info(msg),
    }


def register(cli: click.Group) -> None:
    cli.add_command(download)
    cli.add_command(download_all)
    cli.add_command(profile_photo)
    cli.add_command(set_profile)


@click.command(help="Download media from one or more messages. Example: tg download @alice 42 43 --out ./files")
@click.argument("chat")
@click.argument("ids", metavar="ID", nargs=-1, required=True, type=int)
@click.option("--out", help="Destination directory for downloaded files.")
@json_command
def download(chat: str, ids: tuple[int, ...], out: str | None) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        entity = await peers.resolve(client, chat)
        folder = _target_dir(entity, out)
        fetched = await client.get_messages(entity, ids=list(ids))
        if not isinstance(fetched, list):
            fetched = [fetched]
        results: list[dict] = []
        for msg_id, msg in zip(ids, fetched):
            if msg is None:
                results.append({"id": msg_id, "error": "not_found"})
            elif not msg.media:
                results.append({"id": msg.id, "error": "no_media"})
            else:
                results.append(await _download_message(client, msg, folder))
        return results

    return connection.run(body)


@click.command(
    name="download-all",
    help="Download matching media from chat history. Example: tg download-all @group --type photo --limit 50",
)
@click.argument("chat")
@click.option("--limit", default=100, show_default=True, type=int, help="Maximum number of files to download.")
@click.option(
    "--type",
    "media_type",
    type=click.Choice(["photo", "video", "document", "audio", "voice", "any"]),
    default="any",
    show_default=True,
    help="Filter by media type.",
)
@click.option("--since", help="Stop at messages older than this ISO date/datetime (UTC if naive).")
@click.option("--out", help="Destination directory for downloaded files.")
@json_command
def download_all(chat: str, limit: int, media_type: str, since: str | None, out: str | None) -> dict:
    since_dt = parse_datetime(since) if since else None

    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        folder = _target_dir(entity, out)
        items: list[dict] = []
        async for msg in client.iter_messages(entity):
            if since_dt is not None and msg.date is not None and msg.date < since_dt:
                break
            if not _media_matches(msg, media_type):
                continue
            items.append(await _download_message(client, msg, folder))
            if len(items) >= limit:
                break
        return {"total": len(items), "items": items}

    return connection.run(body)


@click.command(name="profile-photo", help="Download a chat or user's profile photo. Example: tg profile-photo @alice")
@click.argument("chat")
@click.option("--out", help="Destination directory for the profile photo.")
@json_command
def profile_photo(chat: str, out: str | None) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        folder = _target_dir(entity, out)
        target = unique_path(folder, f"{safe_name(utils.get_display_name(entity))}_profile.jpg")
        path = await client.download_profile_photo(entity, file=str(target))
        return {"path": str(path) if path else None}

    return connection.run(body)


@click.command(
    name="set-profile",
    help="Update your profile name, bio, or profile photo. Example: tg set-profile --bio 'Available'",
)
@click.option("--first-name", help="New first name.")
@click.option("--last-name", help="New last name.")
@click.option("--bio", help="New bio/about text.")
@click.option("--photo", help="Local image path to upload as your profile photo.")
@json_command
def set_profile(first_name: str | None, last_name: str | None, bio: str | None, photo: str | None) -> dict:
    if first_name is None and last_name is None and bio is None and photo is None:
        raise CliError("nothing_to_update", "Provide at least one of --first-name, --last-name, --bio, or --photo.")
    photo_path = existing_file(photo) if photo else None

    async def body(client: TelegramClient) -> dict:
        if any(value is not None for value in (first_name, last_name, bio)):
            await client(
                functions.account.UpdateProfileRequest(
                    first_name=first_name,
                    last_name=last_name,
                    about=bio,
                )
            )
        if photo_path is not None:
            uploaded = await client.upload_file(str(photo_path))
            await client(functions.photos.UploadProfilePhotoRequest(file=uploaded))
        return {
            "updated": True,
            "photo_uploaded": photo_path is not None,
            "me": serialize.entity(await client.get_me()),
        }

    return connection.run(body)
