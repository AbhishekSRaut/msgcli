"""Unit tests for msgcli.whatsapp.targets."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from msgcli.core.errors import CliError
from msgcli.whatsapp import jids, targets
from msgcli.whatsapp.store import Store


def _daemon(tmp_path, status: str = "connected", last_error: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        store=Store(tmp_path / "m.sqlite3"),
        status=status,
        last_error=last_error,
        own_jid=lambda: "919999999999@s.whatsapp.net",
    )


def test_chat_me_phone_and_jid(tmp_path) -> None:
    d = _daemon(tmp_path)
    assert jids.to_str(targets.chat(d, "me")) == "919999999999@s.whatsapp.net"
    assert jids.to_str(targets.chat(d, "+91 98765-43210")) == "919876543210@s.whatsapp.net"
    assert jids.to_str(targets.chat(d, "1203@g.us")) == "1203@g.us"


def test_chat_unique_name_and_exact_name_wins(tmp_path) -> None:
    d = _daemon(tmp_path)
    d.store.save_contact("911111111111@s.whatsapp.net", name="Ravi")
    d.store.save_contact("912222222222@s.whatsapp.net", name="Ravi Kumar")
    d.store.save_chat("1203@g.us", name="Family")

    assert jids.to_str(targets.chat(d, "Family")) == "1203@g.us"
    assert jids.to_str(targets.chat(d, "ravi")) == "911111111111@s.whatsapp.net"


def test_chat_ambiguous_and_unknown_errors(tmp_path) -> None:
    d = _daemon(tmp_path)
    d.store.save_contact("911111111111@s.whatsapp.net", name="Priya A")
    d.store.save_contact("912222222222@s.whatsapp.net", name="Priya B")

    with pytest.raises(CliError) as exc_info:
        targets.chat(d, "Priya")
    assert exc_info.value.code == "ambiguous_chat"

    with pytest.raises(CliError) as exc_info:
        targets.chat(d, "NobodyHere")
    assert exc_info.value.code == "chat_not_found"


def test_require_connected_raises_when_pairing(tmp_path) -> None:
    d = _daemon(tmp_path, status="pairing")
    with pytest.raises(CliError) as exc_info:
        targets.require_connected(d)
    assert exc_info.value.code == "not_connected"

    connected = _daemon(tmp_path, status="connected")
    targets.require_connected(connected)


def test_message_missing_raises_message_not_found(tmp_path) -> None:
    d = _daemon(tmp_path)
    with pytest.raises(CliError) as exc_info:
        targets.message(d, "MISSING_ID")
    assert exc_info.value.code == "message_not_found"
