"""The Telegram archive keeps originals, edits and deletions."""
from __future__ import annotations

import datetime as dt

from msgcli.telegram.archive_store import ArchiveStore


def _msg(chat_id: int, msg_id: int, text: str, minute: int = 0) -> dict:
    return {"chat_id": chat_id, "id": msg_id, "date": dt.datetime(2026, 12, 20, 10, minute, tzinfo=dt.timezone.utc),
            "sender_id": 5, "sender": {"name": "Ravi"}, "out": False, "text": text, "media": None,
            "reply_to": None, "edit_date": None}


def test_edit_keeps_original_and_delete_marks(tmp_path) -> None:
    store = ArchiveStore(tmp_path / "a.sqlite3")
    store.save(_msg(5, 1, "first"), "Ravi")
    store.save(_msg(5, 1, "first (edited)"), "Ravi")
    store.save(_msg(-1001, 7, "channel post", 5), "News")
    store.mark_deleted(-1001, [7])
    rows = store.search()
    assert [r["id"] for r in rows] == [1, 7]
    assert rows[0]["text"] == "first (edited)" and rows[0]["original_text"] == "first"
    assert store.search(deleted_only=True)[0]["chat_name"] == "News"
    assert store.search(query="first")[0]["id"] == 1
    assert store.search(chat_id=5)[0]["sender_name"] == "Ravi"
    assert store.stats() == {"messages": 2, "chats": 2, "deleted": 1}


def test_delete_without_chat_only_touches_private_chats(tmp_path) -> None:
    store = ArchiveStore(tmp_path / "a.sqlite3")
    store.save(_msg(5, 3, "private"), "Ravi")
    store.save(_msg(-1001, 3, "channel"), "News")
    store.mark_deleted(None, [3])
    flags = {r["chat_id"]: r["deleted"] for r in store.search()}
    assert flags == {5: True, -1001: False}


def test_record_sent_and_deleted(tmp_path, monkeypatch) -> None:
    from msgcli.telegram import archive_store

    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    result = [_msg(5, 9, "sent by tg"), _msg(5, 10, "second")]
    assert archive_store.record_sent(result) is result
    archive_store.record_deleted(5, [10])
    store = ArchiveStore(tmp_path / "telegram" / "archive.sqlite3")
    assert [(r["id"], r["deleted"]) for r in store.search()] == [(9, False), (10, True)]
    assert archive_store.record_sent({"unrelated": True}) == {"unrelated": True}
