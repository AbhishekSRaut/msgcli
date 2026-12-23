"""Unit tests for msgcli.telegram.serialize.message on stub objects."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from telethon.tl import types

from msgcli.telegram import serialize


def _stub_user(user_id: int = 123, first_name: str = "Alice", username: str = "alice") -> types.User:
    return types.User(id=user_id, first_name=first_name, username=username, bot=False, is_self=False, contact=True)


def test_serialize_message_basic() -> None:
    now = datetime(2026, 5, 1, 12, 30, tzinfo=timezone.utc)
    sender = _stub_user()
    msg = SimpleNamespace(
        id=99,
        chat_id=123,
        date=now,
        edit_date=None,
        out=True,
        sender_id=123,
        sender=sender,
        message="hello world",
        reply_to=SimpleNamespace(reply_to_msg_id=42),
        fwd_from=object(),
        media=None,
        views=7,
        pinned=True,
        grouped_id=None,
    )

    result = serialize.message(msg)

    assert result["id"] == 99
    assert result["chat_id"] == 123
    assert result["date"] == now
    assert result["edit_date"] is None
    assert result["out"] is True
    assert result["sender_id"] == 123
    assert result["sender"] == {
        "id": 123,
        "type": "user",
        "name": "Alice",
        "username": "alice",
        "phone": None,
        "bot": False,
        "is_self": False,
        "contact": True,
    }
    assert result["text"] == "hello world"
    assert result["reply_to"] == 42
    assert result["forwarded"] is True
    assert result["media"] is None
    assert result["views"] == 7
    assert result["pinned"] is True
    assert result["grouped_id"] is None


def test_serialize_message_with_media_and_no_sender() -> None:
    msg = SimpleNamespace(
        id=5,
        chat_id=-1001,
        date=None,
        edit_date=None,
        out=False,
        sender_id=None,
        sender=None,
        message=None,
        reply_to=None,
        fwd_from=None,
        media=SimpleNamespace(),
        photo=True,
        video=False,
        voice=False,
        audio=False,
        sticker=False,
        gif=False,
        document=False,
        file=SimpleNamespace(name="pic.jpg", mime_type="image/jpeg", size=12345),
        views=None,
        pinned=False,
        grouped_id=555,
    )

    result = serialize.message(msg)

    assert result["sender"] is None
    assert result["text"] == ""
    assert result["forwarded"] is False
    assert result["media"] == {"kind": "photo", "name": "pic.jpg", "mime": "image/jpeg", "size": 12345}
    assert result["grouped_id"] == 555
