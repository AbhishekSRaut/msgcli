"""Saved phone-book names win over the person's own profile name."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from msgcli.whatsapp.saved_names import SavedNames
from msgcli.whatsapp.store import Store


class _NoLids:
    def to_pn(self, jid):
        return jid


def _session(path: Path) -> Path:
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE whatsmeow_contacts (our_jid TEXT, their_jid TEXT, first_name TEXT, full_name TEXT, "
               "push_name TEXT, business_name TEXT, redacted_phone TEXT)")
    db.executemany("INSERT INTO whatsmeow_contacts VALUES ('me@s.whatsapp.net',?,?,?,?,NULL,NULL)", [
        ("911111111111@s.whatsapp.net", "Ravi", "Ravi Kumar Office", "Rav"),
        ("912222222222@s.whatsapp.net", "Only First", "", None),
        ("913333333333@s.whatsapp.net", None, None, "Stranger"),
    ])
    db.commit()
    db.close()
    return path


def test_saved_name_beats_push_name(tmp_path: Path) -> None:
    store = Store(tmp_path / "messages.sqlite3")
    store.save_contact("911111111111@s.whatsapp.net", push_name="Rav")
    store.save_contact("913333333333@s.whatsapp.net", push_name="Stranger")
    names = SavedNames(store, _session(tmp_path / "session.sqlite3"), _NoLids())
    assert names.sync() == 2
    assert store.name_of("911111111111@s.whatsapp.net") == "Ravi Kumar Office"
    assert store.name_of("912222222222@s.whatsapp.net") == "Only First"
    assert store.name_of("913333333333@s.whatsapp.net") == "Stranger"  # not saved: profile name stays


def test_missing_session_is_harmless(tmp_path: Path) -> None:
    store = Store(tmp_path / "messages.sqlite3")
    assert SavedNames(store, tmp_path / "nope.sqlite3", _NoLids()).sync() == 0
