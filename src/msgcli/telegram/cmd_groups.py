"""Group, channel, membership, invite, and block commands."""
from __future__ import annotations

import re

import click
from telethon import TelegramClient, functions, types

from msgcli.core.output import json_command
from msgcli.telegram import connection, peers, serialize

_INVITE_LINK = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/(?:\+|joinchat/)([A-Za-z0-9_-]+)/?$")


def register(cli: click.Group) -> None:
    cli.add_command(members)
    cli.add_command(join)
    cli.add_command(leave)
    cli.add_command(create_group)
    cli.add_command(create_channel)
    cli.add_command(invite)
    cli.add_command(kick)
    cli.add_command(invite_link)
    cli.add_command(block)
    cli.add_command(unblock)


@click.command(help="List members of a group or channel. Example: tg members @mygroup --admins")
@click.argument("chat")
@click.option("--limit", default=200, show_default=True, type=int, help="Maximum number of members to return.")
@click.option("--search", default="", help="Filter members by name or username.")
@click.option("--admins", is_flag=True, help="Only list administrators.")
@json_command
def members(chat: str, limit: int, search: str, admins: bool) -> list[dict]:
    async def body(client: TelegramClient) -> list[dict]:
        entity = await peers.resolve(client, chat)
        filt = types.ChannelParticipantsAdmins() if admins else None
        items: list[dict] = []
        async for user in client.iter_participants(entity, limit=limit, search=search, filter=filt):
            data = serialize.entity(user)
            if data is not None:
                items.append(data)
        return items

    return connection.run(body)


@click.command(
    help="Join a public channel/group or an invite link. Example: tg join https://t.me/+AbCdEf",
)
@click.argument("target")
@json_command
def join(target: str) -> dict:
    match = _INVITE_LINK.match(target.strip())

    async def body(client: TelegramClient) -> dict:
        if match:
            result = await client(functions.messages.ImportChatInviteRequest(hash=match.group(1)))
            updates = getattr(result, "updates", result)
            chats = getattr(updates, "chats", None) or getattr(result, "chats", None) or []
            return serialize.entity(chats[0]) if chats else {"joined": True, "target": target}
        entity = await peers.resolve(client, target)
        result = await client(functions.channels.JoinChannelRequest(entity))
        chats = getattr(result, "chats", None) or []
        return serialize.entity(chats[0]) if chats else (serialize.entity(entity) or {"joined": True})

    return connection.run(body)


@click.command(help="Leave a group or channel. Example: tg leave @oldgroup")
@click.argument("chat")
@json_command
def leave(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        await client.delete_dialog(entity)
        return {"chat_id": peers.peer_id(entity), "left": True}

    return connection.run(body)


@click.command(name="create-group", help="Create a basic group chat. Example: tg create-group 'Trip' @alice @bob")
@click.argument("title")
@click.argument("users", metavar="USER", nargs=-1, required=True)
@json_command
def create_group(title: str, users: tuple[str, ...]) -> dict:
    async def body(client: TelegramClient) -> dict:
        resolved = [await peers.resolve(client, user) for user in users]
        result = await client(functions.messages.CreateChatRequest(users=resolved, title=title))
        updates = getattr(result, "updates", result)
        chats = getattr(updates, "chats", None) or getattr(result, "chats", None) or []
        return serialize.entity(chats[0]) if chats else {"created": True, "title": title}

    return connection.run(body)


@click.command(
    name="create-channel",
    help="Create a broadcast channel or supergroup. Example: tg create-channel 'Notes' --megagroup",
)
@click.argument("title")
@click.option("--about", default="", help="Channel or supergroup description.")
@click.option("--megagroup", is_flag=True, help="Create a supergroup instead of a broadcast channel.")
@json_command
def create_channel(title: str, about: str, megagroup: bool) -> dict:
    async def body(client: TelegramClient) -> dict:
        result = await client(
            functions.channels.CreateChannelRequest(
                title=title,
                about=about,
                broadcast=not megagroup,
                megagroup=megagroup,
            )
        )
        chats = getattr(result, "chats", None) or []
        return serialize.entity(chats[0]) if chats else {"created": True, "title": title}

    return connection.run(body)


@click.command(help="Invite users to a group or channel. Example: tg invite @mygroup @alice @bob")
@click.argument("chat")
@click.argument("users", metavar="USER", nargs=-1, required=True)
@json_command
def invite(chat: str, users: tuple[str, ...]) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        resolved = [await peers.resolve(client, user) for user in users]
        if isinstance(entity, types.Channel):
            await client(functions.channels.InviteToChannelRequest(channel=entity, users=resolved))
        else:
            for user in resolved:
                await client(functions.messages.AddChatUserRequest(chat_id=entity.id, user_id=user, fwd_limit=10))
        return {"chat_id": peers.peer_id(entity), "invited": [peers.peer_id(user) for user in resolved]}

    return connection.run(body)


@click.command(help="Kick/remove a user from a group or channel. Example: tg kick @mygroup @spammer")
@click.argument("chat")
@click.argument("user")
@json_command
def kick(chat: str, user: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        target = await peers.resolve(client, user)
        await client.kick_participant(entity, target)
        return {"chat_id": peers.peer_id(entity), "kicked_id": peers.peer_id(target)}

    return connection.run(body)


@click.command(name="invite-link", help="Export an invite link for a group or channel. Example: tg invite-link @mygroup")
@click.argument("chat")
@json_command
def invite_link(chat: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        peer = await client.get_input_entity(entity)
        result = await client(functions.messages.ExportChatInviteRequest(peer=peer))
        return {"link": result.link}

    return connection.run(body)


@click.command(help="Block a user. Example: tg block @spammer")
@click.argument("user")
@json_command
def block(user: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, user)
        await client(functions.contacts.BlockRequest(id=entity))
        return {"user_id": peers.peer_id(entity), "blocked": True}

    return connection.run(body)


@click.command(help="Unblock a user. Example: tg unblock @alice")
@click.argument("user")
@json_command
def unblock(user: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, user)
        await client(functions.contacts.UnblockRequest(id=entity))
        return {"user_id": peers.peer_id(entity), "blocked": False}

    return connection.run(body)
