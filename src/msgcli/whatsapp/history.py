"""Save the history sync WhatsApp sends a newly linked device into the store."""
from __future__ import annotations

from typing import Any

from neonize.proto.Neonize_pb2 import Message as MessageEv
from neonize.proto.Neonize_pb2 import MessageInfo, MessageSource

from msgcli.whatsapp import jids, protos
from msgcli.whatsapp.store import Store, seconds


def web_message_to_event(web: Any, chat_jid: str, own_jid: str | None) -> MessageEv | None:
    """Build the same event shape a live message has, so reply/download work on old messages too."""
    key = web.key
    if not key.ID or not web.HasField("message"):
        return None
    chat = jids.parse(key.remoteJID or chat_jid)
    if chat is None:
        return None
    if key.fromMe:
        sender = jids.parse(own_jid) if own_jid else chat
    elif key.participant or web.participant:
        sender = jids.parse(key.participant or web.participant)
    else:
        sender = chat
    source = MessageSource(Chat=chat, Sender=sender, IsFromMe=bool(key.fromMe),
                           IsGroup=chat.Server == jids.GROUP_SERVER)
    info = MessageInfo(MessageSource=source, ID=key.ID, Timestamp=int(web.messageTimestamp),
                       Pushname=web.pushName or "")
    return protos.complete(MessageEv(Info=info, Message=web.message))


def save_history(store: Store, data: Any, own_jid: str | None) -> dict[str, int]:
    """data is a WAWebProtobufsHistorySync.HistorySync. Returns counts saved."""
    saved_msgs = 0
    for push in data.pushnames:
        store.save_contact(push.ID, push_name=push.pushname)
    for conv in data.conversations:
        chat = conv.ID
        if not chat:
            continue
        store.save_chat(chat, name=conv.name or conv.displayName or None,
                        last_ts=seconds(conv.conversationTimestamp or conv.lastMsgTimestamp or 0),
                        unread=conv.unreadCount, archived=conv.archived, pinned=bool(conv.pinned))
        for item in conv.messages:
            event = web_message_to_event(item.message, chat, own_jid)
            if event is not None:
                store.save_message(event)
                saved_msgs += 1
    return {"conversations": len(data.conversations), "messages": saved_msgs}
