"""Chat, contact, and dialog management commands."""
from __future__ import annotations

import click
from telethon import TelegramClient, functions, types

from msgcli.core.output import json_command
from msgcli.telegram import connection, peers, serialize

_MUTE_FOREVER = 2**31 - 1


def register(cli: click.Group) -> None:
    cli.add_command(chats)
    cli.add_command(resolve)
    cli.add_command(contacts)
    cli.add_command(read)
    cli.add_command(archive)
    cli.add_command(unarchive)
    cli.add_command(mute)
    cli.add_command(delete_chat)


@click.command(
    help="List recent chats/dialogs. Example: tg chats --limit 20 --unread-only --type group",
)
@click.option("--limit", default=50, show_default=True, type=int, help="Maximum number of chats to return.")
@click.option("--archived", is_flag=True, help="List archived chats instead of the main chat list.")
@click.option("--unread-only", is_flag=True, help="Only include chats with unread messages.")
@click.option(
    "--type",
    "chat_type",
    type=click.Choice(["user", "group", "supergroup", "channel"]),
    help="Filter by chat type.",
)
@json_command
def chats(limit: int, archived: bool, unread_only: bool, chat_type: str | None) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        results: list[dict] = []
        iter_limit = None if (unread_only or chat_type) else limit
        async for dialog in client.iter_dialogs(limit=iter_limit, archived=archived):
            ent = serialize.entity(dialog.entity)
            if ent is None:
                continue
            if chat_type and ent["type"] != chat_type:
                continue
            if unread_only and dialog.unread_count <= 0:
                continue
            results.append(
                {
                    **ent,
                    "unread": dialog.unread_count,
                    "pinned": dialog.pinned,
                    "archived": dialog.archived,
                    "last_message": serialize.message(dialog.message) if dialog.message else None,
                    "date": dialog.date,
                }
            )
            if len(results) >= limit:
                break
        return results

    return connection.run(body)


@click.command(
    help="Resolve a username, phone, id, t.me link, or chat title to its Telegram entity. "
    "Example: tg resolve @telegram",
)
@click.argument("chat")
@json_command
def resolve(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        data = serialize.entity(entity) or {}
        if isinstance(entity, types.User):
            try:
                full = await client(functions.users.GetFullUserRequest(entity))
                if full.full_user.about is not None:
                    data["bio"] = full.full_user.about
                    data["about"] = full.full_user.about
            except Exception:  # noqa: BLE001 - optional enrichment
                pass
        elif isinstance(entity, types.Channel):
            try:
                full = await client(functions.channels.GetFullChannelRequest(entity))
                about = getattr(full.full_chat, "about", None)
                if about is not None:
                    data["about"] = about
            except Exception:  # noqa: BLE001 - optional enrichment
                pass
        return data

    return connection.run(body)


@click.command(help="List saved Telegram contacts. Example: tg contacts --limit 200")
@click.option("--limit", default=500, show_default=True, type=int, help="Maximum number of contacts to return.")
@json_command
def contacts(limit: int) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        result = await client(functions.contacts.GetContactsRequest(hash=0))
        users = getattr(result, "users", [])
        return [item for user in users[:limit] if (item := serialize.entity(user)) is not None]

    return connection.run(body)


@click.command(help="Mark all messages in a chat as read. Example: tg read @alice")
@click.argument("chat")
@json_command
def read(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        await client.send_read_acknowledge(entity)
        return {"chat_id": peers.peer_id(entity), "marked_read": True}

    return connection.run(body)


@click.command(help="Archive a chat into the archived folder. Example: tg archive 'Old Project'")
@click.argument("chat")
@json_command
def archive(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        await client.edit_folder(entity, 1)
        return {"chat_id": peers.peer_id(entity), "archived": True}

    return connection.run(body)


@click.command(help="Move a chat back out of the archived folder. Example: tg unarchive 'Old Project'")
@click.argument("chat")
@json_command
def unarchive(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        await client.edit_folder(entity, 0)
        return {"chat_id": peers.peer_id(entity), "archived": False}

    return connection.run(body)


@click.command(help="Mute (or unmute) notifications for a chat. Example: tg mute @news")
@click.argument("chat")
@click.option("--unmute", is_flag=True, help="Unmute notifications instead of muting.")
@json_command
def mute(chat: str, unmute: bool) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        peer = await client.get_input_entity(entity)
        mute_until = 0 if unmute else _MUTE_FOREVER
        await client(
            functions.account.UpdateNotifySettingsRequest(
                peer=types.InputNotifyPeer(peer),
                settings=types.InputPeerNotifySettings(mute_until=mute_until),
            )
        )
        return {"chat_id": peers.peer_id(entity), "muted": not unmute}

    return connection.run(body)


@click.command(name="delete-chat", help="Delete a dialog/chat from your chat list. Example: tg delete-chat @spam")
@click.argument("chat")
@json_command
def delete_chat(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        await client.delete_dialog(entity)
        return {"chat_id": peers.peer_id(entity), "deleted": True}

    return connection.run(body)
