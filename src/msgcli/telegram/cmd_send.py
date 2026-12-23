"""Message sending, editing, reacting, pinning, polls, locations, and contacts."""
from __future__ import annotations

import asyncio

import click
from telethon import TelegramClient, functions, types

from msgcli.core.dates import parse_datetime
from msgcli.core.errors import CliError
from msgcli.core.files import existing_file
from msgcli.core.output import json_command
from msgcli.core.text_input import read_text
from msgcli.telegram import connection, peers, serialize
from msgcli.telegram.archive_store import record_deleted, record_sent

_ACTION_MAP = {
    "typing": "typing",
    "record-audio": "record-audio",
    "upload-photo": "photo",
    "upload-document": "document",
    "cancel": "cancel",
}


def _resolve_parse_mode(mode: str) -> str | None:
    return None if mode == "none" else mode






def register(cli: click.Group) -> None:
    cli.add_command(send)
    cli.add_command(reply)
    cli.add_command(edit)
    cli.add_command(delete)
    cli.add_command(forward)
    cli.add_command(react)
    cli.add_command(pin)
    cli.add_command(typing)
    cli.add_command(poll)
    cli.add_command(location)
    cli.add_command(contact)


@click.command(
    help="Send a message and/or files to a chat (use '-' as TEXT to read stdin). "
    "Example: tg send @alice 'Hello!' --silent",
)
@click.argument("chat")
@click.argument("text", required=False, default=None)
@click.option("--file", "files", multiple=True, help="File path to send (repeat for an album).")
@click.option("--reply-to", type=int, help="Reply to this message ID.")
@click.option("--silent", is_flag=True, help="Send without notification sound.")
@click.option(
    "--parse-mode",
    type=click.Choice(["md", "html", "none"]),
    default="md",
    show_default=True,
    help="Text formatting mode.",
)
@click.option("--schedule", help="Schedule send time as an ISO datetime (UTC if naive).")
@click.option("--no-preview", is_flag=True, help="Disable web page link previews.")
@click.option("--voice", is_flag=True, help="Send audio file as a voice note.")
@click.option("--video-note", is_flag=True, help="Send video file as a round video note.")
@click.option("--force-document", is_flag=True, help="Send media files uncompressed as documents.")
@json_command
def send(
    chat: str,
    text: str | None,
    files: tuple[str, ...],
    reply_to: int | None,
    silent: bool,
    parse_mode: str,
    schedule: str | None,
    no_preview: bool,
    voice: bool,
    video_note: bool,
    force_document: bool,
) -> dict | list[dict]:
    content = read_text(text)
    if not content and not files:
        raise CliError("nothing_to_send", "Provide TEXT or at least one --file to send.")

    file_paths = [str(existing_file(path)) for path in files]
    schedule_dt = parse_datetime(schedule) if schedule else None
    mode = _resolve_parse_mode(parse_mode)

    async def body(client: TelegramClient) -> dict | list[dict]:
        entity = await peers.resolve(client, chat)
        if file_paths:
            target_files: str | list[str] = file_paths[0] if len(file_paths) == 1 else file_paths
            caption = content or None
            sent = await client.send_file(
                entity,
                target_files,
                caption=caption,
                reply_to=reply_to,
                silent=silent,
                parse_mode=mode,
                schedule=schedule_dt,
                voice_note=voice,
                video_note=video_note,
                force_document=force_document,
            )
            if isinstance(sent, list):
                return [serialize.message(msg) for msg in sent]
            return serialize.message(sent)

        sent = await client.send_message(
            entity,
            content or "",
            reply_to=reply_to,
            silent=silent,
            parse_mode=mode,
            schedule=schedule_dt,
            link_preview=not no_preview,
        )
        return serialize.message(sent)

    return record_sent(connection.run(body))


@click.command(help="Reply to a specific message. Example: tg reply @alice 42 'Sounds good!'")
@click.argument("chat")
@click.argument("msg_id", metavar="ID", type=int)
@click.argument("text")
@click.option(
    "--parse-mode",
    type=click.Choice(["md", "html", "none"]),
    default="md",
    show_default=True,
    help="Text formatting mode.",
)
@json_command
def reply(chat: str, msg_id: int, text: str, parse_mode: str) -> dict:
    content = read_text(text) or ""
    if not content:
        raise CliError("nothing_to_send", "Reply TEXT cannot be empty.")
    mode = _resolve_parse_mode(parse_mode)

    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        sent = await client.send_message(entity, content, reply_to=msg_id, parse_mode=mode)
        return serialize.message(sent)

    return record_sent(connection.run(body))


@click.command(help="Edit an existing message. Example: tg edit @alice 42 'Updated text'")
@click.argument("chat")
@click.argument("msg_id", metavar="ID", type=int)
@click.argument("text")
@click.option(
    "--parse-mode",
    type=click.Choice(["md", "html", "none"]),
    default="md",
    show_default=True,
    help="Text formatting mode.",
)
@json_command
def edit(chat: str, msg_id: int, text: str, parse_mode: str) -> dict:
    content = read_text(text) or ""
    mode = _resolve_parse_mode(parse_mode)

    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        edited = await client.edit_message(entity, msg_id, content, parse_mode=mode)
        return serialize.message(edited)

    return record_sent(connection.run(body))


@click.command(help="Delete messages from a chat. Example: tg delete @alice 42 43")
@click.argument("chat")
@click.argument("ids", metavar="ID", nargs=-1, required=True, type=int)
@click.option("--for-me-only", is_flag=True, help="Delete only for your own account instead of revoking.")
@json_command
def delete(chat: str, ids: tuple[int, ...], for_me_only: bool) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        await client.delete_messages(entity, list(ids), revoke=not for_me_only)
        chat_id = peers.peer_id(entity)
        record_deleted(chat_id, list(ids))
        return {"chat_id": chat_id, "deleted": list(ids)}

    return connection.run(body)


@click.command(help="Forward messages to another chat. Example: tg forward @src 10 11 --to @dst --drop-author")
@click.argument("from_chat")
@click.argument("ids", metavar="ID", nargs=-1, required=True, type=int)
@click.option("--to", "to_chat", metavar="CHAT", required=True, help="Destination chat.")
@click.option("--drop-author", is_flag=True, help="Copy without the 'Forwarded from' header.")
@json_command
def forward(from_chat: str, ids: tuple[int, ...], to_chat: str, drop_author: bool) -> dict | list[dict]:
    async def body(client: TelegramClient) -> dict | list[dict]:
        source = await peers.resolve(client, from_chat)
        target = await peers.resolve(client, to_chat)
        sent = await client.forward_messages(target, list(ids), source, drop_author=drop_author)
        if isinstance(sent, list):
            return [serialize.message(msg) for msg in sent]
        return serialize.message(sent)

    return record_sent(connection.run(body))


@click.command(help="React to a message with an emoji (use '' or 'none' to remove). Example: tg react @alice 42 👍")
@click.argument("chat")
@click.argument("msg_id", metavar="ID", type=int)
@click.argument("emoji")
@json_command
def react(chat: str, msg_id: int, emoji: str) -> dict:
    remove = emoji.strip().lower() in ("", "none")

    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        peer = await client.get_input_entity(entity)
        reaction = [] if remove else [types.ReactionEmoji(emoticon=emoji)]
        await client(functions.messages.SendReactionRequest(peer=peer, msg_id=msg_id, reaction=reaction))
        return {"chat_id": peers.peer_id(entity), "id": msg_id, "reaction": None if remove else emoji}

    return connection.run(body)


@click.command(help="Pin or unpin a message in a chat. Example: tg pin @group 42 --notify")
@click.argument("chat")
@click.argument("msg_id", metavar="ID", type=int)
@click.option("--unpin", is_flag=True, help="Unpin the message instead of pinning.")
@click.option("--notify", is_flag=True, help="Notify chat members when pinning.")
@json_command
def pin(chat: str, msg_id: int, unpin: bool, notify: bool) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        if unpin:
            await client.unpin_message(entity, msg_id)
            return {"chat_id": peers.peer_id(entity), "id": msg_id, "pinned": False}
        await client.pin_message(entity, msg_id, notify=notify)
        return {"chat_id": peers.peer_id(entity), "id": msg_id, "pinned": True}

    return connection.run(body)


@click.command(help="Send a chat action indicator (typing, recording, etc.). Example: tg typing @alice --seconds 3")
@click.argument("chat")
@click.option(
    "--action",
    type=click.Choice(["typing", "record-audio", "upload-photo", "upload-document", "cancel"]),
    default="typing",
    show_default=True,
    help="Chat action to broadcast.",
)
@click.option("--seconds", default=5.0, show_default=True, type=float, help="How long to show the action.")
@json_command
def typing(chat: str, action: str, seconds: float) -> dict:
    mapped = _ACTION_MAP[action]

    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        if action == "cancel":
            peer = await client.get_input_entity(entity)
            await client(functions.messages.SetTypingRequest(peer=peer, action=types.SendMessageCancelAction()))
            return {"chat_id": peers.peer_id(entity), "action": action, "seconds": 0}
        async with client.action(entity, mapped):
            await asyncio.sleep(seconds)
        return {"chat_id": peers.peer_id(entity), "action": action, "seconds": seconds}

    return connection.run(body)


@click.command(
    help="Send a poll or quiz. Example: tg poll @group 'Lunch?' Pizza Sushi Tacos --multiple",
)
@click.argument("chat")
@click.argument("question")
@click.argument("options", metavar="OPTION", nargs=-1, required=True)
@click.option("--multiple", is_flag=True, help="Allow selecting multiple answers.")
@click.option("--quiz-answer", type=int, help="Zero-based index of the correct option (creates a quiz).")
@click.option("--anonymous/--public", default=True, show_default=True, help="Keep voters anonymous or show them.")
@json_command
def poll(
    chat: str,
    question: str,
    options: tuple[str, ...],
    multiple: bool,
    quiz_answer: int | None,
    anonymous: bool,
) -> dict:
    if len(options) < 2:
        raise CliError("bad_poll", "A poll requires at least 2 options.")
    if quiz_answer is not None:
        if multiple:
            raise CliError("bad_poll", "Quiz polls cannot use --multiple.")
        if not 0 <= quiz_answer < len(options):
            raise CliError("bad_quiz_answer", f"--quiz-answer must be between 0 and {len(options) - 1}.")

    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        answers = [
            types.PollAnswer(text=types.TextWithEntities(text=opt, entities=[]), option=bytes([i]))
            for i, opt in enumerate(options)
        ]
        poll_obj = types.Poll(
            id=0,
            question=types.TextWithEntities(text=question, entities=[]),
            answers=answers,
            hash=0,
            public_voters=not anonymous,
            multiple_choice=multiple,
            quiz=quiz_answer is not None,
        )
        media = types.InputMediaPoll(
            poll=poll_obj,
            correct_answers=[quiz_answer] if quiz_answer is not None else None,
        )
        sent = await client.send_file(entity, media)
        return serialize.message(sent)

    return record_sent(connection.run(body))


@click.command(help="Send a geographic location pin. Example: tg location @alice 28.6139 77.2090")
@click.argument("chat")
@click.argument("lat", type=float)
@click.argument("lon", type=float)
@json_command
def location(chat: str, lat: float, lon: float) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        media = types.InputMediaGeoPoint(types.InputGeoPoint(lat=lat, long=lon))
        sent = await client.send_file(entity, media)
        return serialize.message(sent)

    return record_sent(connection.run(body))


@click.command(help="Send a contact card. Example: tg contact @alice +919876543210 Ada Lovelace")
@click.argument("chat")
@click.argument("phone")
@click.argument("first_name")
@click.argument("last_name", required=False, default="")
@json_command
def contact(chat: str, phone: str, first_name: str, last_name: str) -> dict:
    async def body(client: TelegramClient) -> dict:
        entity = await peers.resolve(client, chat)
        media = types.InputMediaContact(
            phone_number=phone,
            first_name=first_name,
            last_name=last_name,
            vcard="",
        )
        sent = await client.send_file(entity, media)
        return serialize.message(sent)

    return record_sent(connection.run(body))
