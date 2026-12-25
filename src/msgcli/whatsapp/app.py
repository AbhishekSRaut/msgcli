"""`wa` root command: registers every command group. Each group lives in its own module."""
from __future__ import annotations

import click

from msgcli.core.remote import forward_if_remote

from msgcli.whatsapp import cmd_account, cmd_groups, cmd_listen, cmd_media, cmd_read, cmd_send, cmd_story


@click.group(help="WhatsApp from the command line (linked device via neonize/whatsmeow). Every command prints "
                  "JSON. A background daemon keeps the connection and a local message store; any command starts it.")
def cli() -> None:
    pass


for module in (cmd_account, cmd_read, cmd_send, cmd_media, cmd_groups, cmd_listen, cmd_story):
    module.register(cli)


def main() -> None:
    forward_if_remote("wa")
    cli()
