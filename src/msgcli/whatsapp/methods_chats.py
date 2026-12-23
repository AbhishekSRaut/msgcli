"""Daemon methods that read state: status, chats, messages, contacts, listen events."""
from __future__ import annotations

from typing import Any

from neonize.utils.enum import ChatPresence, ChatPresenceMedia, ReceiptType

from msgcli.core.errors import CliError
from msgcli.whatsapp import jids, targets
from msgcli.whatsapp.daemon import Daemon
from msgcli.whatsapp.store import seconds


def status(d: Daemon) -> dict[str, Any]:
    return d.info()


def chats(d: Daemon, limit: int = 50, kind: str | None = None, unread_only: bool = False) -> list[dict[str, Any]]:
    return d.store.chats(limit, kind, unread_only)


def messages(d: Daemon, chat: str | None = None, limit: int = 50, before: int | None = None,
             after: int | None = None, query: str | None = None, media_only: bool = False,
             include_hidden: bool = False) -> list[dict[str, Any]]:
    chat_jid = targets.chat_str(d, chat) if chat else None
    return d.store.messages(chat_jid, limit, before, after, query, media_only, include_hidden)


def get_message(d: Daemon, id: str, chat: str | None = None) -> dict[str, Any]:  # noqa: A002
    found = d.store.message(id, targets.chat_str(d, chat) if chat else None)
    if found is None:
        raise CliError("message_not_found", f"Message {id} is not in the local store.")
    return found


def contacts(d: Daemon, query: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
    return d.store.contacts(query, limit)


def resolve(d: Daemon, chat: str) -> dict[str, Any]:
    jid = targets.chat_str(d, chat)
    return {"jid": jid, "type": jids.kind(jid), "name": d.store.name_of(jid)}


def check(d: Daemon, numbers: list[str]) -> list[dict[str, Any]]:
    targets.require_connected(d)
    found = d.client.is_on_whatsapp(*[n.lstrip("+").replace(" ", "") for n in numbers])
    return [{"query": r.Query, "jid": jids.to_str(r.JID), "on_whatsapp": r.IsIn,
             "business_name": r.VerifiedName.Details.verifiedName if r.HasField("VerifiedName") else None}
            for r in found]


def user_info(d: Daemon, chat: str) -> dict[str, Any]:
    targets.require_connected(d)
    jid = targets.chat(d, chat)
    infos = d.client.get_user_info(jid)
    if not infos:
        raise CliError("not_found", "No WhatsApp user info.")
    info = infos[0].UserInfo
    return {"jid": jids.to_str(jid), "name": d.store.name_of(jids.to_str(jid)), "about": info.Status,
            "lid": jids.to_str(info.LID), "devices": len(info.Devices)}


def mark_read(d: Daemon, chat: str) -> dict[str, Any]:
    targets.require_connected(d)
    chat_jid = targets.chat(d, chat)
    chat_text = jids.to_str(chat_jid) or ""
    unread = [m for m in d.store.messages(chat_text, limit=100) if not m["from_me"]][-20:]
    for m in unread:
        sender = jids.parse(m["sender"]) if m["sender"] else chat_jid
        d.client.mark_read(m["id"], chat=chat_jid, sender=sender, receipt=ReceiptType.READ)
    d.store.save_chat(chat_text, unread=0)
    return {"chat": chat_text, "marked_read": len(unread)}


def typing(d: Daemon, chat: str, state: str = "typing") -> dict[str, Any]:
    targets.require_connected(d)
    presence = ChatPresence.CHAT_PRESENCE_PAUSED if state == "paused" else ChatPresence.CHAT_PRESENCE_COMPOSING
    media = ChatPresenceMedia.CHAT_PRESENCE_MEDIA_AUDIO if state == "recording" else ChatPresenceMedia.CHAT_PRESENCE_MEDIA_TEXT
    d.client.send_chat_presence(targets.chat(d, chat), presence, media)
    return {"chat": targets.chat_str(d, chat), "state": state}


def request_history(d: Daemon, chat: str, count: int = 50) -> dict[str, Any]:
    """Ask the phone for messages older than the oldest one stored for this chat."""
    targets.require_connected(d)
    chat_text = targets.chat_str(d, chat)
    oldest = d.store.messages(chat_text, limit=1_000_000, include_hidden=True)[:1]
    if not oldest:
        raise CliError("no_anchor", "No stored message in this chat to page back from.")
    ev = d.store.raw_message(oldest[0]["id"], chat_text)
    d.client.request_history_sync(ev.Info.MessageSource.Chat, ev.Info.ID, ev.Info.MessageSource.IsFromMe,
                                  seconds(ev.Info.Timestamp) * 1000, count)
    return {"requested": count, "anchor": oldest[0]["id"],
            "note": "Older messages arrive in the background; run wa messages again in a few seconds."}


def events(d: Daemon, after: int = 0, timeout: float = 25.0) -> dict[str, Any]:
    last, items = d.events_after(int(after), min(float(timeout), 60.0))
    return {"last": last, "events": items}


def logout(d: Daemon) -> dict[str, Any]:
    d.client.logout()
    d.status = "logged_out"
    return {"status": "logged_out"}


METHODS = {f.__name__: f for f in (status, chats, messages, get_message, contacts, resolve, check, user_info,
                                     mark_read, typing, request_history, events, logout)}
