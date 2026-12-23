"""Unit tests for msgcli.whatsapp.store."""
from __future__ import annotations

import datetime as dt

from neonize.proto.Neonize_pb2 import Message as MessageEv
from neonize.proto.Neonize_pb2 import MessageInfo, MessageSource
from neonize.proto.waCommon.WACommon_pb2 import MessageKey
from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import ImageMessage, Message, ReactionMessage

from msgcli.whatsapp import jids
from msgcli.whatsapp.store import Store


def _event(
    chat_user: str,
    msg_id: str,
    body: Message,
    *,
    chat_server: str = "s.whatsapp.net",
    sender_user: str | None = None,
    from_me: bool = False,
    ts: int = 1734600000,
    push_name: str = "",
) -> MessageEv:
    chat = jids.make(chat_user, chat_server)
    sender = jids.make(sender_user or chat_user, "s.whatsapp.net")
    empty_jid = jids.make("", "")
    src = MessageSource(
        Chat=chat,
        Sender=sender,
        IsFromMe=from_me,
        IsGroup=chat_server == jids.GROUP_SERVER,
        SenderAlt=empty_jid,
        RecipientAlt=empty_jid,
        BroadcastListOwner=empty_jid,
    )
    info = MessageInfo(
        MessageSource=src,
        ID=msg_id,
        ServerID=0,
        Type="text",
        Pushname=push_name,
        Timestamp=ts,
        Category="",
        Multicast=False,
        MediaType="",
        Edit="",
    )
    return MessageEv(
        Info=info,
        Message=body,
        IsEphemeral=False,
        IsViewOnce=False,
        IsViewOnceV2=False,
        IsViewOnceV2Extension=False,
        IsDocumentWithCaption=False,
        IsLottieSticker=False,
        IsEdit=False,
        UnavailableRequestID="",
        RetryCount=0,
    )


def test_save_message_and_ms_timestamp(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    ms_ts = 1734600000000
    ev = _event(
        "919876543210",
        "MSG1",
        Message(conversation="hi"),
        from_me=False,
        ts=ms_ts,
        push_name="Ravi Push",
    )
    saved = store.save_message(ev)
    expected_iso = dt.datetime.fromtimestamp(1734600000, dt.timezone.utc).isoformat()
    assert saved["chat"] == "919876543210@s.whatsapp.net"
    assert saved["sender"] == "919876543210@s.whatsapp.net"
    assert saved["from_me"] is False
    assert saved["text"] == "hi"
    assert saved["timestamp"] == expected_iso


def test_messages_order_limit_and_filters(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    chat = "919876543210@s.whatsapp.net"
    for i, text in enumerate(("first alpha", "second beta", "third alpha"), start=1):
        store.save_message(_event("919876543210", f"M{i}", Message(conversation=text), ts=1734600000 + i))
    store.save_message(
        _event(
            "919876543210",
            "M4",
            Message(imageMessage=ImageMessage(caption="photo alpha", mimetype="image/png")),
            ts=1734600004,
        )
    )
    store.save_message(
        _event(
            "919876543210",
            "M5",
            Message(reactionMessage=ReactionMessage(key=MessageKey(ID="M1"), text="❤️")),
            ts=1734600005,
        )
    )

    # Oldest-first order, limit takes newest N (hidden reaction excluded by default)
    newest_two = store.messages(chat, limit=2)
    assert [m["id"] for m in newest_two] == ["M3", "M4"]

    # Query filter
    alpha = store.messages(chat, query="alpha")
    assert [m["id"] for m in alpha] == ["M1", "M3", "M4"]

    # Media only
    media = store.messages(chat, media_only=True)
    assert [m["id"] for m in media] == ["M4"]

    # Hidden reactions excluded unless include_hidden=True
    assert all(m["id"] != "M5" for m in store.messages(chat))
    with_hidden = store.messages(chat, include_hidden=True)
    assert [m["id"] for m in with_hidden] == ["M1", "M2", "M3", "M4", "M5"]


def test_edit_and_delete(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    chat = "919876543210@s.whatsapp.net"
    store.save_message(_event("919876543210", "E1", Message(conversation="old"), ts=1734600000))

    store.apply_edit(chat, "E1", "new text")
    msg = store.message("E1", chat)
    assert msg is not None and msg["text"] == "new text" and msg["deleted"] is False

    store.mark_deleted(chat, "E1")
    msg = store.message("E1", chat)
    assert msg is not None and msg["deleted"] is True


def test_chats_ordering_last_message_and_unread(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    c1 = "911111111111@s.whatsapp.net"
    c2 = "912222222222@s.whatsapp.net"
    store.save_message(_event("911111111111", "A1", Message(conversation="older"), ts=100))
    store.save_message(_event("912222222222", "B1", Message(conversation="newer"), ts=200))
    store.save_chat(c1, pinned=True)

    all_chats = store.chats(limit=10)
    # Pinned chat comes first despite older last_ts
    assert [c["jid"] for c in all_chats] == [c1, c2]
    assert all_chats[0]["last_message"]["id"] == "A1"
    assert all_chats[1]["last_message"]["id"] == "B1"

    store.bump_unread(c2)
    unread = store.chats(limit=10, unread_only=True)
    assert [c["jid"] for c in unread] == [c2]
    assert unread[0]["unread"] == 1


def test_contacts_name_preference_and_find_by_name(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    jid = "919876543210@s.whatsapp.net"
    store.save_contact(jid, push_name="Ravi Push")
    assert store.name_of(jid) == "Ravi Push"

    store.save_contact(jid, name="Ravi Saved")
    assert store.name_of(jid) == "Ravi Saved"

    store.save_chat("1203@g.us", name="Ravi Family Group", last_ts=100)
    matches = dict(store.find_by_name("Ravi"))
    assert matches == {jid: "Ravi Saved", "1203@g.us": "Ravi Family Group"}


def test_raw_message_round_trip_and_stats(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    chat = "919876543210@s.whatsapp.net"
    store.save_message(_event("919876543210", "RAW1", Message(conversation="payload"), ts=1734600000, push_name="R"))

    raw = store.raw_message("RAW1", chat)
    assert raw is not None
    assert raw.Info.ID == "RAW1"
    assert raw.Message.conversation == "payload"

    assert store.stats() == {"messages": 1, "chats": 1, "contacts": 1}


def test_save_minimal_message_event_without_all_required_proto2_fields(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    src = MessageSource(
        Chat=jids.make("919876543210", "s.whatsapp.net"),
        Sender=jids.make("919876543210", "s.whatsapp.net"),
        IsFromMe=False,
        IsGroup=False,
    )
    ev = MessageEv(
        Info=MessageInfo(MessageSource=src, ID="MIN1", Timestamp=1734600000),
        Message=Message(conversation="partial"),
    )
    saved = store.save_message(ev)
    assert saved["id"] == "MIN1"
