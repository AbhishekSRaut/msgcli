"""Read a WhatsApp message body: its text, its media kind and its file details."""
from __future__ import annotations

from typing import Any

from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import Message

_WRAPPERS = ("ephemeralMessage", "viewOnceMessage", "viewOnceMessageV2", "viewOnceMessageV2Extension",
             "documentWithCaptionMessage", "editedMessage")
MEDIA_FIELDS = {
    "imageMessage": "image",
    "videoMessage": "video",
    "audioMessage": "audio",
    "documentMessage": "document",
    "stickerMessage": "sticker",
    "ptvMessage": "video_note",
}


def unwrap(msg: Message) -> Message:
    """Peel ephemeral / view-once / edited wrappers down to the real content."""
    for _ in range(5):
        for field in _WRAPPERS:
            if msg.HasField(field):
                msg = getattr(msg, field).message
                break
        else:
            return msg
    return msg


def media_field(msg: Message) -> str | None:
    inner = unwrap(msg)
    for field in MEDIA_FIELDS:
        if inner.HasField(field):
            return field
    return None


def describe(msg: Message) -> dict[str, Any]:
    """{"type", "text", "media": {...} | None, "quoted_id"} for any message body."""
    inner = unwrap(msg)
    info: dict[str, Any] = {"type": "text", "text": "", "media": None, "quoted_id": None}
    if inner.conversation:
        info["text"] = inner.conversation
    elif inner.HasField("extendedTextMessage"):
        ext = inner.extendedTextMessage
        info["text"] = ext.text
        info["quoted_id"] = ext.contextInfo.stanzaID or None
    field = media_field(inner)
    if field:
        media = getattr(inner, field)
        kind = MEDIA_FIELDS[field]
        if field == "audioMessage" and media.PTT:
            kind = "voice"
        info["type"] = kind
        info["text"] = getattr(media, "caption", "") or info["text"]
        info["quoted_id"] = media.contextInfo.stanzaID or info["quoted_id"]
        info["media"] = {
            "kind": kind,
            "mime": getattr(media, "mimetype", "") or None,
            "size": getattr(media, "fileLength", 0) or None,
            "name": getattr(media, "fileName", "") or None,
            "seconds": getattr(media, "seconds", 0) or None,
        }
        return info
    for field, kind in (("reactionMessage", "reaction"), ("locationMessage", "location"),
                        ("contactMessage", "contact"), ("pollCreationMessage", "poll"),
                        ("pollCreationMessageV3", "poll"), ("protocolMessage", "protocol"),
                        ("pollUpdateMessage", "poll_vote"), ("liveLocationMessage", "live_location")):
        if inner.HasField(field):
            info["type"] = kind
            part = getattr(inner, field)
            if kind == "reaction":
                info["text"] = part.text
                info["quoted_id"] = part.key.ID
            elif kind == "location":
                info["location"] = {"lat": part.degreesLatitude, "lon": part.degreesLongitude, "name": part.name}
            elif kind == "contact":
                info["text"] = part.displayName
                info["vcard"] = part.vcard
            elif kind == "poll":
                info["text"] = part.name
                info["options"] = [o.optionName for o in part.options]
            break
    return info
