"""`wa story`: post, list and delete your WhatsApp stories (the "Status" tab), and see who they reach."""
from __future__ import annotations

import click

from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.core.text_input import read_text
from msgcli.whatsapp.rpc_client import call


def register(cli: click.Group) -> None:
    cli.add_command(story)


@click.group(help="WhatsApp stories (the Status tab): a photo, video or text your contacts see for 24 hours. "
                  "For the 'about' line on your profile use: wa about")
def story() -> None:
    pass


@story.command(help="Post a story. Real people see it: check 'wa story audience' first. With --file, TEXT is the "
                    "caption. TEXT '-' reads stdin. Example: wa story post 'Good morning' --file photo.jpg")
@click.argument("text", required=False)
@click.option("--file", "path", help="Photo or video.")
@json_command
def post(text: str | None, path: str | None) -> dict:
    text = read_text(text)
    if not text and not path:
        raise CliError("nothing_to_send", "Give TEXT and/or --file.")
    return call("story_post", {"text": text, "path": path})


@story.command(help="Who will see a story: the phone's status privacy setting and the number of people.")
@json_command
def audience() -> dict:
    return call("story_audience", {})


@story.command("list", help="Your own stories from the last 24 hours that were posted with wa or seen by it.")
@json_command
def list_() -> list:
    return call("story_list", {})


@story.command(help="Delete your own stories for everyone. Example: wa story delete 3EB0C431D5A3B2F")
@click.argument("story_ids", nargs=-1, required=True)
@json_command
def delete(story_ids: tuple[str, ...]) -> list:
    return [call("story_delete", {"id": i}) for i in story_ids]
