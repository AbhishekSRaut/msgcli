"""`tg` root command: registers every command group. Each group lives in its own module."""
from __future__ import annotations

import click

from msgcli.core.remote import forward_if_remote

from msgcli.telegram import cmd_account, cmd_archive, cmd_chats, cmd_groups, cmd_media, cmd_messages, cmd_send, cmd_stream


@click.group(help="Telegram from the command line (your own user account, via Telethon). Every command prints JSON.")
def cli() -> None:
    pass


for module in (cmd_account, cmd_archive, cmd_chats, cmd_messages, cmd_send, cmd_media, cmd_groups, cmd_stream):
    module.register(cli)


def main() -> None:
    forward_if_remote("tg")
    cli()
