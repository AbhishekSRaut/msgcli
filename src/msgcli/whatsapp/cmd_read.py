"""Reading commands: chats, messages, search, unread, contacts, lookups, mark read, older history."""
from __future__ import annotations

import click

from msgcli.core.dates import epoch
from msgcli.core.output import json_command
from msgcli.whatsapp.rpc_client import call

CHAT_HELP = "CHAT is a phone number (919876543210), a jid, 'me', or part of a contact/group name."


def register(cli: click.Group) -> None:
    for command in (chats, messages, get, search, unread, contacts, resolve, check, info, read, history):
        cli.add_command(command)


@click.command(help="List chats, newest first, with their last message. Example: wa chats --type group")
@click.option("--limit", default=50, show_default=True)
@click.option("--type", "kind", type=click.Choice(["user", "group", "channel"]))
@click.option("--unread-only", is_flag=True)
@json_command
def chats(limit: int, kind: str | None, unread_only: bool) -> list:
    return call("chats", {"limit": limit, "kind": kind, "unread_only": unread_only})


@click.command(help=f"Messages of one chat from the local store, oldest first. {CHAT_HELP} "
                    "Example: wa messages 919876543210 --limit 20 --since 2026-12-01")
@click.argument("chat")
@click.option("--limit", default=50, show_default=True)
@click.option("--since", help="Only messages at/after this ISO date-time (UTC if no offset).")
@click.option("--before", help="Only messages before this ISO date-time.")
@click.option("--media-only", is_flag=True)
@click.option("--all-types", is_flag=True, help="Also show reactions, poll votes and protocol messages.")
@json_command
def messages(chat: str, limit: int, since: str | None, before: str | None, media_only: bool, all_types: bool) -> list:
    return call("messages", {"chat": chat, "limit": limit, "after": epoch(since), "before": epoch(before),
                             "media_only": media_only, "include_hidden": all_types})


@click.command(help="One stored message by its id. Example: wa get 3EB0C431D5A3B2F")
@click.argument("message_id")
@click.option("--chat", help="Chat the message is in (only needed if ids clash).")
@json_command
def get(message_id: str, chat: str | None) -> dict:
    return call("get_message", {"id": message_id, "chat": chat})


@click.command(help="Search message text in the local store. Example: wa search invoice --chat 'Accounts'")
@click.argument("query")
@click.option("--chat")
@click.option("--limit", default=50, show_default=True)
@click.option("--since")
@json_command
def search(query: str, chat: str | None, limit: int, since: str | None) -> list:
    return call("messages", {"chat": chat, "query": query, "limit": limit, "after": epoch(since)})


@click.command(help="Chats with unread messages and their latest messages.")
@click.option("--limit", default=20, show_default=True, help="Max chats.")
@click.option("--per-chat", default=20, show_default=True)
@json_command
def unread(limit: int, per_chat: int) -> list:
    out = []
    for chat in call("chats", {"limit": limit, "unread_only": True}):
        msgs = call("messages", {"chat": chat["jid"], "limit": min(per_chat, max(chat["unread"], 1))})
        out.append({"chat": {k: chat[k] for k in ("jid", "name", "type")}, "unread": chat["unread"],
                    "messages": msgs})
    return out


@click.command(help="Known contacts (saved names and push names). Example: wa contacts --query ravi")
@click.option("--query")
@click.option("--limit", default=500, show_default=True)
@json_command
def contacts(query: str | None, limit: int) -> list:
    return call("contacts", {"query": query, "limit": limit})


@click.command(help=f"Show which jid a name/number resolves to. {CHAT_HELP}")
@click.argument("chat")
@json_command
def resolve(chat: str) -> dict:
    return call("resolve", {"chat": chat})


@click.command(help="Check whether phone numbers use WhatsApp. Example: wa check 919876543210 14155550100")
@click.argument("numbers", nargs=-1, required=True)
@json_command
def check(numbers: tuple[str, ...]) -> list:
    return call("check", {"numbers": list(numbers)})


@click.command(help="A user's about text, lid and device count.")
@click.argument("chat")
@json_command
def info(chat: str) -> dict:
    return call("user_info", {"chat": chat})


@click.command(help="Mark a chat's latest messages as read (sends blue ticks).")
@click.argument("chat")
@json_command
def read(chat: str) -> dict:
    return call("mark_read", {"chat": chat})


@click.command(help="Ask the phone for older messages of a chat (they arrive in the background; the phone must "
                    "be online). Run `wa messages CHAT` again after a few seconds.")
@click.argument("chat")
@click.option("--count", default=50, show_default=True)
@json_command
def history(chat: str, count: int) -> dict:
    return call("request_history", {"chat": chat, "count": count})
