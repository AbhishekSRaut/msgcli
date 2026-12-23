"""`tg archiver run` (the always-on saver service) and `tg archiver search` (read what it saved)."""
from __future__ import annotations

import asyncio
import logging
import logging.handlers
from typing import Any

import click
from telethon import TelegramClient, events, utils

from msgcli.core.dates import parse_datetime
from msgcli.core.output import json_command
from msgcli.core.paths import service_dir
from msgcli.telegram import connection, peers, serialize
from msgcli.telegram.archive_store import ArchiveStore

log = logging.getLogger("msgcli.tg.archive")


def register(cli: click.Group) -> None:
    cli.add_command(archiver)


def _store() -> ArchiveStore:
    return ArchiveStore(service_dir("telegram") / "archive.sqlite3")


@click.group(help="The archiver: a saved copy of every Telegram message (kept even after edits/deletes). Never saves media files.")
def archiver() -> None:
    pass


@archiver.command("run", help="Run the archiver until stopped (the msgcli-tg-archive service runs this).")
def run() -> None:
    folder = service_dir("telegram")
    handler = logging.handlers.RotatingFileHandler(folder / "archive.log", maxBytes=5_000_000, backupCount=3,
                                                   encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("telethon").setLevel(logging.WARNING)
    store = _store()

    async def body(client: TelegramClient) -> None:
        async def save(event: Any) -> None:
            try:
                chat = await event.get_chat()
                store.save(serialize.message(event.message), utils.get_display_name(chat) if chat else None)
            except Exception:  # noqa: BLE001 - one bad message must not stop the archiver
                log.exception("could not save a message")

        client.add_event_handler(save, events.NewMessage())
        client.add_event_handler(save, events.MessageEdited())

        @client.on(events.MessageDeleted())
        async def deleted(event: events.MessageDeleted.Event) -> None:
            store.mark_deleted(event.chat_id, list(event.deleted_ids))

        log.info("archiver running: %s", store.stats())
        await client.catch_up()
        await client.run_until_disconnected()

    while True:  # reconnect forever; systemd restarts us on crashes too
        try:
            connection.run_with_updates(body)
        except KeyboardInterrupt:
            return
        except Exception:  # noqa: BLE001
            log.exception("archiver stopped; retrying in 30s")
        asyncio.run(asyncio.sleep(30))


@archiver.command("search", help="Search the saved archive (works for deleted/edited messages too). "
                                "Example: tg archiver search --chat @alice --deleted-only")
@click.option("--chat", help="Only this chat (resolved through Telegram).")
@click.option("--query", help="Text to look for (current or original text).")
@click.option("--since", help="ISO date/time.")
@click.option("--deleted-only", is_flag=True)
@click.option("--limit", default=50, show_default=True)
@json_command
def search(chat: str | None, query: str | None, since: str | None, deleted_only: bool, limit: int) -> list:
    chat_id = None
    if chat:
        async def body(client: TelegramClient) -> int:
            return peers.peer_id(await peers.resolve(client, chat))
        chat_id = connection.run(body)
    since_iso = parse_datetime(since).isoformat() if since else None
    return _store().search(chat_id, query, since_iso, deleted_only, limit)


@archiver.command("stats", help="How much the archive holds.")
@json_command
def stats() -> dict:
    return _store().stats()
