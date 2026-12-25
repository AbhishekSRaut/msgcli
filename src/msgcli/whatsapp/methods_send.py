"""Daemon methods that send: text, files, replies, reactions, edits, deletes, forwards, polls..."""
from __future__ import annotations


from typing import Any

from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import LocationMessage, Message
from neonize.utils.enum import VoteType

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file, media_kind
from msgcli.whatsapp import jids, link_card, protos, targets
from msgcli.whatsapp.daemon import Daemon


def record_sent(d: Daemon, chat: str, resp: Any) -> dict[str, Any]:
    """Store our own sent message too, so it shows up in `wa messages`."""
    from neonize.proto.Neonize_pb2 import Message as MessageEv
    from neonize.proto.Neonize_pb2 import MessageInfo, MessageSource

    chat_jid = jids.parse(chat)
    own = jids.parse(d.own_jid() or chat)
    ev = MessageEv(Info=MessageInfo(MessageSource=MessageSource(Chat=chat_jid, Sender=own, IsFromMe=True,
                                                                IsGroup=chat_jid.Server == jids.GROUP_SERVER),
                                    ID=resp.ID, Timestamp=int(resp.Timestamp)), Message=resp.Message)
    protos.complete(ev)
    return d.store.save_message(ev)


def send_text(d: Daemon, chat: str, text: str, reply_to: str | None = None, link_preview: bool = True) -> dict[str, Any]:
    targets.require_connected(d)
    to = targets.chat(d, chat)
    if not text:
        raise CliError("nothing_to_send", "Empty message.")
    # Never neonize's own link_preview: the server refuses it with 479 (see link_card.py).
    body: Any = (link_card.text_with_card(text) if link_preview else None) or text
    if reply_to:
        quoted = targets.message(d, reply_to, chat)
        resp = d.client.reply_message(body, quoted, to=to)
    else:
        resp = d.client.send_message(to, body)
    return record_sent(d, jids.to_str(to) or "", resp)


def send_file(d: Daemon, chat: str, path: str, caption: str | None = None, reply_to: str | None = None,
              as_kind: str | None = None, voice: bool = False, view_once: bool = False) -> dict[str, Any]:
    """as_kind: image | video | audio | document | sticker (default: from the file type)."""
    targets.require_connected(d)
    to = targets.chat(d, chat)
    file = existing_file(path)
    kind = "audio" if voice else (as_kind or media_kind(file))
    quoted = targets.message(d, reply_to, chat) if reply_to else None
    data = str(file)
    c = d.client
    if kind == "image":
        resp = c.send_image(to, data, caption=caption, quoted=quoted, viewonce=view_once)
    elif kind == "video":
        resp = c.send_video(to, data, caption=caption, quoted=quoted, viewonce=view_once)
    elif kind == "audio":
        resp = c.send_audio(to, data, ptt=voice, quoted=quoted)
    elif kind == "sticker":
        resp = c.send_sticker(to, data, quoted=quoted)
    elif kind == "document":
        import mimetypes
        resp = c.send_document(to, data, caption=caption, filename=file.name, title=file.name,
                               mimetype=mimetypes.guess_type(file.name)[0] or "application/octet-stream",
                               quoted=quoted)
    else:
        raise CliError("bad_kind", f"Unknown media kind '{kind}'.")
    return record_sent(d, jids.to_str(to) or "", resp)


def react(d: Daemon, chat: str, id: str, emoji: str = "") -> dict[str, Any]:  # noqa: A002
    targets.require_connected(d)
    ev = targets.message(d, id, chat)
    src = ev.Info.MessageSource
    msg = d.client.build_reaction(src.Chat, src.Sender, id, emoji)
    d.client.send_message(src.Chat, msg)
    return {"chat": jids.to_str(src.Chat), "id": id, "reaction": emoji or None}


def edit(d: Daemon, chat: str, id: str, text: str) -> dict[str, Any]:  # noqa: A002
    targets.require_connected(d)
    ev = targets.message(d, id, chat)
    if not ev.Info.MessageSource.IsFromMe:
        raise CliError("not_own_message", "You can only edit your own messages.")
    d.client.edit_message(ev.Info.MessageSource.Chat, id, Message(conversation=text))
    chat_text = jids.to_str(ev.Info.MessageSource.Chat) or ""
    d.store.apply_edit(chat_text, id, text)
    return {"chat": chat_text, "id": id, "text": text}


def delete(d: Daemon, chat: str, id: str) -> dict[str, Any]:  # noqa: A002
    """Delete for everyone (own messages, or any message in a group you admin)."""
    targets.require_connected(d)
    ev = targets.message(d, id, chat)
    src = ev.Info.MessageSource
    d.client.revoke_message(src.Chat, src.Sender, id)
    chat_text = jids.to_str(src.Chat) or ""
    d.store.mark_deleted(chat_text, id)
    return {"chat": chat_text, "id": id, "deleted": True}


def forward(d: Daemon, chat: str, id: str, to: str) -> dict[str, Any]:  # noqa: A002
    targets.require_connected(d)
    ev = targets.message(d, id, chat)
    dest = targets.chat(d, to)
    msg = Message()
    msg.CopyFrom(ev.Message)
    resp = d.client.send_message(dest, msg)
    return record_sent(d, jids.to_str(dest) or "", resp)


def location(d: Daemon, chat: str, lat: float, lon: float, name: str = "", address: str = "") -> dict[str, Any]:
    targets.require_connected(d)
    to = targets.chat(d, chat)
    msg = Message(locationMessage=LocationMessage(degreesLatitude=float(lat), degreesLongitude=float(lon),
                                                  name=name, address=address))
    return record_sent(d, jids.to_str(to) or "", d.client.send_message(to, msg))


def contact_card(d: Daemon, chat: str, name: str, phone: str) -> dict[str, Any]:
    targets.require_connected(d)
    to = targets.chat(d, chat)
    return record_sent(d, jids.to_str(to) or "", d.client.send_contact(to, name, phone.lstrip("+")))


def poll(d: Daemon, chat: str, question: str, options: list[str], multiple: bool = False) -> dict[str, Any]:
    targets.require_connected(d)
    if len(options) < 2:
        raise CliError("bad_poll", "A poll needs at least 2 options.")
    to = targets.chat(d, chat)
    msg = d.client.build_poll_vote_creation(question, options,
                                            VoteType.MULTIPLE if multiple else VoteType.SINGLE)
    return record_sent(d, jids.to_str(to) or "", d.client.send_message(to, msg))


def set_status(d: Daemon, text: str) -> dict[str, Any]:
    """Change your WhatsApp 'about' text."""
    targets.require_connected(d)
    d.client.set_status_message(text)
    return {"about": text}


METHODS = {f.__name__: f for f in (send_text, send_file, react, edit, delete, forward, location, contact_card,
                                     poll, set_status)}

