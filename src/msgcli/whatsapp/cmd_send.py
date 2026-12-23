"""Sending commands: send (text/files), reply, react, edit, delete, forward, location, contact, poll, typing, about."""
from __future__ import annotations

import click

from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.core.text_input import read_text
from msgcli.whatsapp.rpc_client import call


def register(cli: click.Group) -> None:
    for command in (send, reply, react, edit, delete, forward, location, contact, poll, typing, about):
        cli.add_command(command)


@click.command(help="Send text and/or files. TEXT '-' reads stdin. With --file, TEXT becomes the caption of the "
                    "first file. Kind (image/video/audio/document/sticker) comes from the file type unless --as. "
                    "Examples: wa send 919876543210 'Hello' | wa send 'Family' --file photo.jpg 'Look!' | "
                    "wa send me --file report.pdf")
@click.argument("chat")
@click.argument("text", required=False)
@click.option("--file", "files", multiple=True, help="File to send (repeat for several).")
@click.option("--as", "as_kind", type=click.Choice(["image", "video", "audio", "document", "sticker"]))
@click.option("--voice", is_flag=True, help="Send an audio file as a voice note (ogg/opus works best).")
@click.option("--view-once", is_flag=True)
@click.option("--reply-to", help="Message id to quote.")
@click.option("--no-preview", is_flag=True, help="No link preview for URLs in text.")
@json_command
def send(chat: str, text: str | None, files: tuple[str, ...], as_kind: str | None, voice: bool, view_once: bool,
         reply_to: str | None, no_preview: bool) -> dict | list:
    text = read_text(text)
    if not text and not files:
        raise CliError("nothing_to_send", "Give TEXT and/or --file.")
    if not files:
        return call("send_text", {"chat": chat, "text": text, "reply_to": reply_to, "link_preview": not no_preview})
    sent = []
    for n, path in enumerate(files):
        sent.append(call("send_file", {"chat": chat, "path": path, "caption": text if n == 0 else None,
                                       "reply_to": reply_to if n == 0 else None, "as_kind": as_kind,
                                       "voice": voice, "view_once": view_once}))
    return sent[0] if len(sent) == 1 else sent


@click.command(help="Reply to (quote) a message. Example: wa reply 919876543210 3EB0C431D5A3B2F 'Yes, done'")
@click.argument("chat")
@click.argument("message_id")
@click.argument("text")
@json_command
def reply(chat: str, message_id: str, text: str) -> dict:
    return call("send_text", {"chat": chat, "text": read_text(text), "reply_to": message_id})


@click.command(help="React to a message with an emoji; EMOJI 'none' removes your reaction.")
@click.argument("chat")
@click.argument("message_id")
@click.argument("emoji")
@json_command
def react(chat: str, message_id: str, emoji: str) -> dict:
    return call("react", {"chat": chat, "id": message_id, "emoji": "" if emoji.lower() == "none" else emoji})


@click.command(help="Edit one of your own sent messages (WhatsApp allows ~15 minutes).")
@click.argument("chat")
@click.argument("message_id")
@click.argument("text")
@json_command
def edit(chat: str, message_id: str, text: str) -> dict:
    return call("edit", {"chat": chat, "id": message_id, "text": read_text(text)})


@click.command(help="Delete a message for everyone (your own, or any if you are group admin).")
@click.argument("chat")
@click.argument("message_ids", nargs=-1, required=True)
@json_command
def delete(chat: str, message_ids: tuple[str, ...]) -> list:
    return [call("delete", {"chat": chat, "id": i}) for i in message_ids]


@click.command(help="Forward stored messages (text or media) to another chat. "
                    "Example: wa forward 919876543210 3EB0C431D5A3B2F --to 'Family'")
@click.argument("chat")
@click.argument("message_ids", nargs=-1, required=True)
@click.option("--to", "to", required=True, help="Destination chat.")
@json_command
def forward(chat: str, message_ids: tuple[str, ...], to: str) -> list:
    return [call("forward", {"chat": chat, "id": i, "to": to}) for i in message_ids]


@click.command(help="Send a location pin. Example: wa location me 19.0760 72.8777 --name Mumbai")
@click.argument("chat")
@click.argument("lat", type=float)
@click.argument("lon", type=float)
@click.option("--name", default="")
@click.option("--address", default="")
@json_command
def location(chat: str, lat: float, lon: float, name: str, address: str) -> dict:
    return call("location", {"chat": chat, "lat": lat, "lon": lon, "name": name, "address": address})


@click.command(help="Send a contact card. Example: wa contact me 'Ravi Kumar' 919876543210")
@click.argument("chat")
@click.argument("name")
@click.argument("phone")
@json_command
def contact(chat: str, name: str, phone: str) -> dict:
    return call("contact_card", {"chat": chat, "name": name, "phone": phone})


@click.command(help="Send a poll. Example: wa poll 'Family' 'Dinner?' Pizza Biryani --multiple")
@click.argument("chat")
@click.argument("question")
@click.argument("options", nargs=-1, required=True)
@click.option("--multiple", is_flag=True, help="Allow choosing several options.")
@json_command
def poll(chat: str, question: str, options: tuple[str, ...], multiple: bool) -> dict:
    return call("poll", {"chat": chat, "question": question, "options": list(options), "multiple": multiple})


@click.command(help="Show 'typing…' or 'recording audio…' in a chat (or stop it with paused).")
@click.argument("chat")
@click.option("--state", type=click.Choice(["typing", "recording", "paused"]), default="typing", show_default=True)
@json_command
def typing(chat: str, state: str) -> dict:
    return call("typing", {"chat": chat, "state": state})


@click.command(help="Set your WhatsApp 'about' text.")
@click.argument("text")
@json_command
def about(text: str) -> dict:
    return call("set_status", {"text": text})
