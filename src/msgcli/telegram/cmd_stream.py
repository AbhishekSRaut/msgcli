"""Live event stream command (`tg listen`), emitting one JSON object per line."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import click
from telethon import TelegramClient, events, utils

from msgcli.core.errors import CliError
from msgcli.core.files import safe_name, unique_path
from msgcli.core.output import emit_line, fail
from msgcli.core.paths import downloads_dir
from msgcli.telegram import connection, peers, serialize


def register(cli: click.Group) -> None:
    cli.add_command(listen)


async def _download_event_media(client: TelegramClient, msg: Any, out: str | None) -> str | None:
    if out:
        folder = Path(out).expanduser()
    else:
        chat = await msg.get_chat()
        label = f"{utils.get_display_name(chat)}_{msg.chat_id}" if chat is not None else str(msg.chat_id)
        folder = downloads_dir("telegram") / safe_name(label)
    folder.mkdir(parents=True, exist_ok=True)
    file_meta = msg.file
    fallback = f"{msg.id}{file_meta.ext}" if (file_meta and file_meta.ext) else str(msg.id)
    name = (file_meta.name if file_meta else None) or fallback
    target = unique_path(folder, name)
    path = await client.download_media(msg, file=str(target))
    return str(path) if path else None


@click.command(
    help="Stream incoming, edited, and deleted messages as JSON lines. "
    "Example: tg listen --incoming-only --timeout 60",
)
@click.option("--chat", "chats", multiple=True, help="Watch only this chat (repeatable).")
@click.option("--incoming-only", is_flag=True, help="Only emit incoming messages (ignore your own).")
@click.option("--timeout", default=0.0, show_default=True, type=float, help="Stop after N seconds (0 = forever).")
@click.option("--download", is_flag=True, help="Download attached media automatically.")
@click.option("--out", help="Destination directory when using --download.")
def listen(chats: tuple[str, ...], incoming_only: bool, timeout: float, download: bool, out: str | None) -> None:
    async def body(client: TelegramClient) -> None:
        chat_filter = [await peers.resolve(client, chat) for chat in chats] if chats else None
        incoming = True if incoming_only else None

        @client.on(events.NewMessage(chats=chat_filter, incoming=incoming))
        async def on_new(event: events.NewMessage.Event) -> None:
            payload: dict[str, Any] = {"event": "message", "message": serialize.message(event.message)}
            if download and event.message.media:
                payload["path"] = await _download_event_media(client, event.message, out)
            emit_line(payload)

        @client.on(events.MessageEdited(chats=chat_filter, incoming=incoming))
        async def on_edit(event: events.MessageEdited.Event) -> None:
            payload: dict[str, Any] = {"event": "edited", "message": serialize.message(event.message)}
            if download and event.message.media:
                payload["path"] = await _download_event_media(client, event.message, out)
            emit_line(payload)

        @client.on(events.MessageDeleted(chats=chat_filter))
        async def on_delete(event: events.MessageDeleted.Event) -> None:
            emit_line({"event": "deleted", "chat_id": event.chat_id, "ids": list(event.deleted_ids)})

        emit_line({"event": "ready"})
        if timeout > 0:
            try:
                await asyncio.wait_for(client.run_until_disconnected(), timeout=timeout)
            except asyncio.TimeoutError:
                pass
        else:
            await client.run_until_disconnected()

    try:
        connection.run_unlocked_copy(body)
    except CliError as exc:
        fail(exc.code, exc.message)
    except KeyboardInterrupt:
        return
    except Exception as exc:  # noqa: BLE001 - report failures as JSON
        fail(type(exc).__name__, str(exc) or repr(exc))
