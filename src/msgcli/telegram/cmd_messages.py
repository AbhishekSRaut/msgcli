"""Message reading, search, unread, and thread commands."""
from __future__ import annotations


import click
from telethon import TelegramClient

from msgcli.core.dates import parse_datetime
from msgcli.core.output import json_command
from msgcli.telegram import connection, peers, serialize




def register(cli: click.Group) -> None:
    cli.add_command(messages)
    cli.add_command(get)
    cli.add_command(search)
    cli.add_command(unread)
    cli.add_command(replies)


@click.command(
    help="Read messages from a chat. Example: tg messages @alice --limit 20 --since 2026-01-01",
)
@click.argument("chat")
@click.option("--limit", default=50, show_default=True, type=int, help="Maximum number of messages to return.")
@click.option("--offset-id", default=0, show_default=True, type=int, help="Return messages older than this message ID.")
@click.option("--min-id", default=0, show_default=True, type=int, help="Return messages newer than this message ID.")
@click.option("--from", "from_user", help="Filter to messages sent by this user.")
@click.option("--since", help="Stop at messages older than this ISO date/datetime (UTC if naive).")
@click.option("--reverse", is_flag=True, help="Return oldest messages first.")
@click.option("--media-only", is_flag=True, help="Only include messages that contain media.")
@json_command
def messages(
    chat: str,
    limit: int,
    offset_id: int,
    min_id: int,
    from_user: str | None,
    since: str | None,
    reverse: bool,
    media_only: bool,
) -> list[dict]:
    since_dt = parse_datetime(since) if since else None

    async def body(client: TelegramClient) -> list[dict]:
        entity = await peers.resolve(client, chat)
        sender = await peers.resolve(client, from_user) if from_user else None
        iter_limit = None if media_only else limit
        kwargs: dict = {
            "limit": iter_limit,
            "offset_id": offset_id,
            "min_id": min_id,
            "from_user": sender,
            "reverse": reverse,
        }
        if reverse and since_dt is not None:
            kwargs["offset_date"] = since_dt

        results: list[dict] = []
        async for msg in client.iter_messages(entity, **kwargs):
            if since_dt is not None and msg.date is not None:
                if msg.date < since_dt:
                    if reverse:
                        continue
                    break
            if media_only and not msg.media:
                continue
            results.append(serialize.message(msg))
            if len(results) >= limit:
                break
        return results

    return connection.run(body)


@click.command(help="Fetch specific messages by ID (missing IDs return null). Example: tg get @alice 10 11 12")
@click.argument("chat")
@click.argument("ids", metavar="ID", nargs=-1, required=True, type=int)
@json_command
def get(chat: str, ids: tuple[int, ...]) -> list[dict | None]:
    async def body(client: TelegramClient) -> list[dict | None]:
        entity = await peers.resolve(client, chat)
        fetched = await client.get_messages(entity, ids=list(ids))
        if not isinstance(fetched, list):
            fetched = [fetched]
        return [serialize.message(msg) if msg is not None else None for msg in fetched]

    return connection.run(body)


@click.command(
    help="Search messages globally or within one chat. Example: tg search invoice --chat @billing --limit 20",
)
@click.argument("query")
@click.option("--chat", help="Limit search to this chat.")
@click.option("--limit", default=50, show_default=True, type=int, help="Maximum number of matches to return.")
@json_command
def search(query: str, chat: str | None, limit: int) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        entity = await peers.resolve(client, chat) if chat else None
        return [serialize.message(msg) async for msg in client.iter_messages(entity, limit=limit, search=query)]

    return connection.run(body)


@click.command(
    help="List chats with unread messages along with their latest unread messages. "
    "Example: tg unread --limit 10 --per-chat 5",
)
@click.option("--limit", default=20, show_default=True, type=int, help="Maximum number of unread chats to return.")
@click.option("--per-chat", default=20, show_default=True, type=int, help="Maximum unread messages per chat.")
@json_command
def unread(limit: int, per_chat: int) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        results: list[dict] = []
        async for dialog in client.iter_dialogs():
            if dialog.unread_count <= 0:
                continue
            count = min(dialog.unread_count, per_chat)
            msgs = [serialize.message(msg) async for msg in client.iter_messages(dialog.entity, limit=count)]
            results.append(
                {
                    "chat": serialize.entity(dialog.entity),
                    "unread": dialog.unread_count,
                    "messages": msgs,
                }
            )
            if len(results) >= limit:
                break
        return results

    return connection.run(body)


@click.command(help="Read replies/comments in a message thread. Example: tg replies @channel 42 --limit 30")
@click.argument("chat")
@click.argument("msg_id", metavar="ID", type=int)
@click.option("--limit", default=50, show_default=True, type=int, help="Maximum number of replies to return.")
@json_command
def replies(chat: str, msg_id: int, limit: int) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        entity = await peers.resolve(client, chat)
        return [serialize.message(msg) async for msg in client.iter_messages(entity, limit=limit, reply_to=msg_id)]

    return connection.run(body)
