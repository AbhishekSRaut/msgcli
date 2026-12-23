"""`mail` root command: registers every command group. Each group lives in its own module."""
from __future__ import annotations

import click

from msgcli.mail import cmd_manage, cmd_read, cmd_send


@click.group(help="Gmail from the command line (IMAP/SMTP with an app password). Every command prints JSON.")
def cli() -> None:
    pass


for module in (cmd_read, cmd_send, cmd_manage):
    module.register(cli)


def main() -> None:
    cli()
