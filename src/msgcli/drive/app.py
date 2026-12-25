"""`drive` root command: registers every command group. Each group lives in its own module."""
from __future__ import annotations

import click

from msgcli.drive import cmd_account, cmd_manage, cmd_ocr, cmd_read, cmd_share, cmd_upload


@click.group(help="Google Drive from the command line. FILE is a Drive id, a Drive link, or an exact file name. "
                  "Every command prints JSON.")
def cli() -> None:
    pass


for module in (cmd_account, cmd_read, cmd_upload, cmd_manage, cmd_share, cmd_ocr):
    module.register(cli)


def main() -> None:
    cli()
