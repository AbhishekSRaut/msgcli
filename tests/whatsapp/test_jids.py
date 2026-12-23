"""Unit tests for msgcli.whatsapp.jids."""
from __future__ import annotations

from msgcli.whatsapp import jids


def test_parse_international_phone() -> None:
    jid = jids.parse("+91 98765-43210")
    assert jid is not None
    assert jid.User == "919876543210"
    assert jid.Server == "s.whatsapp.net"


def test_parse_c_us_normalizes_server() -> None:
    jid = jids.parse("123@c.us")
    assert jid is not None
    assert jid.User == "123"
    assert jid.Server == "s.whatsapp.net"


def test_parse_drops_device_suffix() -> None:
    jid = jids.parse("9198:12@s.whatsapp.net")
    assert jid is not None
    assert jid.User == "9198"
    assert jid.Server == "s.whatsapp.net"
    assert jid.Device == 0


def test_parse_group_jid() -> None:
    jid = jids.parse("1203@g.us")
    assert jid is not None
    assert jid.User == "1203"
    assert jid.Server == "g.us"


def test_parse_name_returns_none() -> None:
    assert jids.parse("Ravi") is None


def test_to_str_round_trip() -> None:
    for raw in ("919876543210@s.whatsapp.net", "1203@g.us", "456@lid", "status@broadcast", "999@newsletter"):
        parsed = jids.parse(raw)
        assert parsed is not None
        assert jids.to_str(parsed) == raw
    assert jids.to_str(None) is None


def test_kind_values() -> None:
    assert jids.kind("1203@g.us") == "group"
    assert jids.kind("919876543210@s.whatsapp.net") == "user"
    assert jids.kind("456@lid") == "user"
    assert jids.kind("999@newsletter") == "channel"
    assert jids.kind("status@broadcast") == "broadcast"
    assert jids.kind("foo@custom") == "custom"


def test_non_device_strips_device() -> None:
    jid = jids.make("9198", "s.whatsapp.net")
    jid.Device = 7
    clean = jids.non_device(jid)
    assert clean.User == "9198"
    assert clean.Server == "s.whatsapp.net"
    assert clean.Device == 0
