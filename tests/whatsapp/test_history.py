"""Unit tests for msgcli.whatsapp.history."""
from __future__ import annotations

from neonize.proto.waCommon.WACommon_pb2 import MessageKey
from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import Message
from neonize.proto.waHistorySync.WAWebProtobufsHistorySync_pb2 import (
    Conversation,
    HistorySync,
    HistorySyncMsg,
    Pushname,
)
from neonize.proto.waWeb.WAWebProtobufsWeb_pb2 import WebMessageInfo

from msgcli.whatsapp import jids
from msgcli.whatsapp.history import save_history, web_message_to_event
from msgcli.whatsapp.store import Store


def test_web_message_to_event_maps_senders_and_flags() -> None:
    own_jid = "919999999999@s.whatsapp.net"
    direct_jid = "919876543210@s.whatsapp.net"
    group_jid = "120363000000000@g.us"
    member_jid = "918888888888@s.whatsapp.net"

    ev_from_me = web_message_to_event(
        WebMessageInfo(
            key=MessageKey(remoteJID=direct_jid, fromMe=True, ID="D2"),
            message=Message(conversation="hi"),
            messageTimestamp=1734600020,
        ),
        direct_jid,
        own_jid,
    )
    assert ev_from_me is not None
    assert jids.to_str(ev_from_me.Info.MessageSource.Sender) == own_jid
    assert ev_from_me.Info.MessageSource.IsFromMe is True
    assert ev_from_me.Info.MessageSource.IsGroup is False

    ev_group = web_message_to_event(
        WebMessageInfo(
            key=MessageKey(remoteJID=group_jid, fromMe=False, ID="G1", participant=member_jid),
            message=Message(conversation="group hi"),
            messageTimestamp=1734600030,
            pushName="Anita",
        ),
        group_jid,
        own_jid,
    )
    assert ev_group is not None
    assert jids.to_str(ev_group.Info.MessageSource.Sender) == member_jid
    assert ev_group.Info.MessageSource.IsGroup is True
    assert ev_group.Info.Pushname == "Anita"


def test_save_history_imports_conversations_messages_and_pushnames(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    own_jid = "919999999999@s.whatsapp.net"
    direct_jid = "919876543210@s.whatsapp.net"
    group_jid = "120363000000000@g.us"
    member_jid = "918888888888@s.whatsapp.net"

    data = HistorySync(
        pushnames=[Pushname(ID=member_jid, pushname="Anita")],
        conversations=[
            Conversation(
                ID=direct_jid,
                name="Ravi",
                conversationTimestamp=1734600020,
                unreadCount=2,
                messages=[
                    HistorySyncMsg(
                        message=WebMessageInfo(
                            key=MessageKey(remoteJID=direct_jid, fromMe=False, ID="D1"),
                            message=Message(conversation="hello from Ravi"),
                            messageTimestamp=1734600010,
                            pushName="Ravi Push",
                        )
                    ),
                    HistorySyncMsg(
                        message=WebMessageInfo(
                            key=MessageKey(remoteJID=direct_jid, fromMe=True, ID="D2"),
                            message=Message(conversation="hi Ravi"),
                            messageTimestamp=1734600020,
                        )
                    ),
                ],
            ),
            Conversation(
                ID=group_jid,
                displayName="Weekend Plan",
                lastMsgTimestamp=1734600030000,
                unreadCount=1,
                messages=[
                    HistorySyncMsg(
                        message=WebMessageInfo(
                            key=MessageKey(
                                remoteJID=group_jid,
                                fromMe=False,
                                ID="G1",
                                participant=member_jid,
                            ),
                            message=Message(conversation="see you Saturday"),
                            messageTimestamp=1734600030,
                            pushName="Anita",
                        )
                    ),
                ],
            ),
        ],
    )

    counts = save_history(store, data, own_jid)
    assert counts == {"conversations": 2, "messages": 3}

    chats = {c["jid"]: c for c in store.chats(limit=10)}
    assert set(chats) == {direct_jid, group_jid}
    assert chats[direct_jid]["name"] == "Ravi"
    assert chats[direct_jid]["unread"] == 2
    assert chats[group_jid]["name"] == "Weekend Plan"
    assert chats[group_jid]["unread"] == 1

    direct_msgs = {m["id"]: m for m in store.messages(direct_jid)}
    assert direct_msgs["D1"]["sender"] == direct_jid
    assert direct_msgs["D1"]["from_me"] is False
    assert direct_msgs["D2"]["sender"] == own_jid
    assert direct_msgs["D2"]["from_me"] is True

    group_msg = store.message("G1", group_jid)
    assert group_msg is not None
    assert group_msg["sender"] == member_jid
    assert group_msg["sender_name"] == "Anita"
    assert store.name_of(member_jid) == "Anita"
