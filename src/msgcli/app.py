"""`msgcli` umbrella command: `msgcli wa ...` and `msgcli tg ...`."""
from __future__ import annotations

import click

from msgcli.core.remote import forward_if_remote

from msgcli.telegram.app import cli as tg_cli
from msgcli.whatsapp.app import cli as wa_cli
from msgcli.mail.app import cli as mail_cli
from msgcli.drive.app import cli as drive_cli


@click.group(help="Agent-friendly WhatsApp (wa) and Telegram (tg) command line. Every command prints JSON.")
def cli() -> None:
    pass


cli.add_command(tg_cli, "tg")
cli.add_command(wa_cli, "wa")
cli.add_command(mail_cli, "mail")
cli.add_command(drive_cli, "drive")


def main() -> None:
    import sys

    if len(sys.argv) > 1 and sys.argv[1] in ("wa", "tg"):
        prog = sys.argv.pop(1)
        forward_if_remote(prog)
        sys.argv.insert(1, prog)
    cli()
