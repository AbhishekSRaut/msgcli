"""Group and block-list commands."""
from __future__ import annotations

import click

from msgcli.core.output import json_command
from msgcli.whatsapp.rpc_client import call


def register(cli: click.Group) -> None:
    for command in (groups, group_info, create_group, members, leave, invite_link, join, set_group, block, unblock,
                    blocklist):
        cli.add_command(command)


@click.command(help="List groups you are in (asks WhatsApp, also refreshes names in the local store).")
@json_command
def groups() -> list:
    return call("groups")


@click.command("group-info", help="Group details with all participants. Example: wa group-info 'Family'")
@click.argument("chat")
@json_command
def group_info(chat: str) -> dict:
    return call("group_info", {"chat": chat})


@click.command("create-group", help="Create a group. Example: wa create-group 'Trip' 919876543210 918888888888")
@click.argument("name")
@click.argument("members", nargs=-1, required=True)
@json_command
def create_group(name: str, members: tuple[str, ...]) -> dict:
    return call("create_group", {"name": name, "members": list(members)})


@click.command(help="Add, remove, promote or demote group members. Example: wa members 'Trip' add 919876543210")
@click.argument("chat")
@click.argument("action", type=click.Choice(["add", "remove", "promote", "demote"]))
@click.argument("users", nargs=-1, required=True)
@json_command
def members(chat: str, action: str, users: tuple[str, ...]) -> list:
    return call("change_members", {"chat": chat, "members": list(users), "action": action})


@click.command(help="Leave a group.")
@click.argument("chat")
@json_command
def leave(chat: str) -> dict:
    return call("leave_group", {"chat": chat})


@click.command("invite-link", help="Get (or --revoke and renew) a group's invite link.")
@click.argument("chat")
@click.option("--revoke", is_flag=True)
@json_command
def invite_link(chat: str, revoke: bool) -> dict:
    return call("invite_link", {"chat": chat, "revoke": revoke})


@click.command(help="Join a group with an invite link (https://chat.whatsapp.com/CODE or just CODE).")
@click.argument("link")
@json_command
def join(link: str) -> dict:
    return call("join_group", {"link": link})


@click.command("set-group", help="Change a group's name, description (--topic) or photo.")
@click.argument("chat")
@click.option("--name")
@click.option("--topic")
@click.option("--photo")
@json_command
def set_group(chat: str, name: str | None, topic: str | None, photo: str | None) -> dict:
    return call("set_group", {"chat": chat, "name": name, "topic": topic, "photo": photo})


@click.command(help="Block a user.")
@click.argument("chat")
@json_command
def block(chat: str) -> dict:
    return call("block", {"chat": chat})


@click.command(help="Unblock a user.")
@click.argument("chat")
@json_command
def unblock(chat: str) -> dict:
    return call("block", {"chat": chat, "unblock": True})


@click.command(help="List blocked users.")
@json_command
def blocklist() -> list:
    return call("blocklist")
