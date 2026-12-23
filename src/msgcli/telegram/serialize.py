"""Plain-dict views of Telethon objects, the shape every tg command prints."""
from __future__ import annotations

from typing import Any

from telethon import utils
from telethon.tl import types


def entity(obj: Any) -> dict[str, Any] | None:
    if obj is None:
        return None
    kind = "user"
    if isinstance(obj, types.Chat):
        kind = "group"
    elif isinstance(obj, types.Channel):
        kind = "channel" if obj.broadcast else "supergroup"
    data: dict[str, Any] = {
        "id": utils.get_peer_id(obj),
        "type": kind,
        "name": utils.get_display_name(obj),
        "username": getattr(obj, "username", None),
    }
    if isinstance(obj, types.User):
        data.update(phone=obj.phone, bot=bool(obj.bot), is_self=bool(obj.is_self), contact=bool(obj.contact))
    return data


def media_info(msg: Any) -> dict[str, Any] | None:
    if not msg.media:
        return None
    file = msg.file
    kind = type(msg.media).__name__.replace("MessageMedia", "").lower()
    if msg.photo:
        kind = "photo"
    elif msg.video:
        kind = "video"
    elif msg.voice:
        kind = "voice"
    elif msg.audio:
        kind = "audio"
    elif msg.sticker:
        kind = "sticker"
    elif msg.gif:
        kind = "gif"
    elif msg.document:
        kind = "document"
    info: dict[str, Any] = {"kind": kind}
    if file is not None:
        info.update(name=file.name, mime=file.mime_type, size=file.size)
    return info


def message(msg: Any) -> dict[str, Any]:
    reply = msg.reply_to
    return {
        "id": msg.id,
        "chat_id": msg.chat_id,
        "date": msg.date,
        "edit_date": msg.edit_date,
        "out": bool(msg.out),
        "sender_id": msg.sender_id,
        "sender": entity(msg.sender) if msg.sender else None,
        "text": msg.message or "",
        "reply_to": getattr(reply, "reply_to_msg_id", None) if reply else None,
        "forwarded": msg.fwd_from is not None,
        "media": media_info(msg),
        "views": msg.views,
        "pinned": bool(msg.pinned),
        "grouped_id": msg.grouped_id,
    }
