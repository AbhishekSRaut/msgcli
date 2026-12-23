"""@lid ids are mapped to phone ids and stored rows move with them."""
from __future__ import annotations

from types import SimpleNamespace

from neonize.proto.Neonize_pb2 import Message as MessageEv
from neonize.proto.Neonize_pb2 import MessageInfo, MessageSource
from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import Message

from msgcli.whatsapp import jids
from msgcli.whatsapp.lid import LidResolver
from msgcli.whatsapp.store import Store

LID = "100000000000001@lid"
PN = "919876543210@s.whatsapp.net"


def _event(chat: str, msg_id: str, ts: int) -> MessageEv:
    src = MessageSource(Chat=jids.parse(chat), Sender=jids.parse(chat), IsFromMe=False, IsGroup=False)
    return MessageEv(Info=MessageInfo(MessageSource=src, ID=msg_id, Timestamp=ts), Message=Message(conversation="x"))


def _resolver(store: Store, known: dict[str, str]) -> LidResolver:
    def get_pn_from_lid(jid):
        text = jids.to_str(jid)
        if text not in known:
            raise ValueError("unknown")
        return jids.parse(known[text])
    return LidResolver(SimpleNamespace(get_pn_from_lid=get_pn_from_lid), store)


def test_to_pn_maps_and_moves_rows(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    store.save_message(_event(LID, "A", 100))
    store.save_message(_event(PN, "B", 200))
    store.save_contact(LID, push_name="Ravi")
    store.bump_unread(LID)
    resolver = _resolver(store, {LID: PN})
    assert jids.to_str(resolver.to_pn(jids.parse(LID))) == PN
    msgs = store.messages(PN)
    assert [m["id"] for m in msgs] == ["A", "B"]
    assert all(m["sender"] == PN for m in msgs)
    assert store.messages(LID) == []
    assert [c["jid"] for c in store.chats(10)] == [PN]
    assert store.chats(10)[0]["unread"] == 1
    assert store.name_of(PN) == "Ravi"


def test_unknown_lid_stays_and_is_retried_later(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    store.save_message(_event(LID, "A", 100))
    known: dict[str, str] = {}
    resolver = _resolver(store, known)
    assert jids.to_str(resolver.to_pn(jids.parse(LID))) == LID
    known[LID] = PN  # whatsmeow learns the mapping later
    assert resolver.normalize_store() == 1
    assert store.messages(PN)[0]["id"] == "A"


def test_normalize_message_rewrites_event(tmp_path) -> None:
    store = Store(tmp_path / "m.sqlite3")
    ev = _event(LID, "C", 300)
    _resolver(store, {LID: PN}).normalize_message(ev)
    assert jids.to_str(ev.Info.MessageSource.Chat) == PN
    assert jids.to_str(ev.Info.MessageSource.Sender) == PN


def test_phone_and_group_jids_untouched(tmp_path) -> None:
    resolver = _resolver(Store(tmp_path / "m.sqlite3"), {})
    for text in (PN, "120363000000000@g.us"):
        assert jids.to_str(resolver.to_pn(jids.parse(text))) == text
