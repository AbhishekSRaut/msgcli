"""Find the chat or stored message a command refers to (inside the daemon)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from neonize.proto.Neonize_pb2 import JID
from neonize.proto.Neonize_pb2 import Message as MessageEv

from msgcli.core.errors import CliError
from msgcli.whatsapp import jids

if TYPE_CHECKING:
    from msgcli.whatsapp.daemon import Daemon


def require_connected(d: "Daemon") -> None:
    if d.status != "connected":
        hint = d.last_error or "Run: wa status"
        raise CliError("not_connected", f"WhatsApp is {d.status}. {hint}")


def chat(d: "Daemon", text: str) -> JID:
    """me | phone number | full JID | part of a contact/chat/group name."""
    value = (text or "").strip()
    if not value:
        raise CliError("bad_chat", "Empty chat name.")
    if value.lower() in ("me", "self"):
        own = d.own_jid()
        if not own:
            raise CliError("not_logged_in", "Own number unknown until WhatsApp is linked.")
        return jids.parse(own)  # type: ignore[return-value]
    parsed = jids.parse(value)
    if parsed is not None:
        lids = getattr(d, "lids", None)
        return lids.to_pn(parsed) if lids is not None else parsed
    matches = d.store.find_by_name(value)
    exact = [m for m in matches if m[1].casefold() == value.casefold()]
    if len(exact) == 1 or len(matches) == 1:
        return jids.parse((exact or matches)[0][0])  # type: ignore[return-value]
    if matches:
        listed = ", ".join(f"{name} ({jid})" for jid, name in matches[:10])
        raise CliError("ambiguous_chat", f"'{value}' matches several chats: {listed}. Use the jid.")
    raise CliError("chat_not_found", f"No contact, chat or group named '{value}'. Use a phone number or jid.")


def chat_str(d: "Daemon", text: str) -> str:
    return jids.to_str(chat(d, text)) or ""


def message(d: "Daemon", msg_id: str, chat_text: str | None = None) -> MessageEv:
    chat_jid = chat_str(d, chat_text) if chat_text else None
    ev = d.store.raw_message(msg_id, chat_jid)
    if ev is None:
        raise CliError("message_not_found", f"Message {msg_id} is not in the local store.")
    return ev
