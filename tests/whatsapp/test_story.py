"""Unit tests for `wa story` (daemon methods and the CLI side)."""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest
from click.testing import CliRunner
from neonize.proto.Neonize_pb2 import SendResponse, StatusPrivacy
from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import ImageMessage, Message

from msgcli.core.errors import CliError
from msgcli.whatsapp import jids, methods_story
from msgcli.whatsapp.app import cli
from msgcli.whatsapp.rpc_server import all_methods
from msgcli.whatsapp.store import Store

A, B, C = (jids.parse(n) for n in ("911111111111", "912222222222", "913333333333"))


class FakeClient:
    def __init__(self, privacy: list[StatusPrivacy], contacts: list[tuple]):
        self.privacy, self.sent, self.revoked = privacy, [], []
        people = [SimpleNamespace(JID=j, Info=SimpleNamespace(FullName=name)) for j, name in contacts]
        self.contact = SimpleNamespace(get_all_contacts=lambda: people)

    def get_status_privacy(self):
        return self.privacy

    def _answer(self, to, message):
        self.sent.append((jids.to_str(to), message))
        return SendResponse(ID=f"S{len(self.sent)}", Timestamp=int(time.time()), Message=message)

    def send_message(self, to, message):
        return self._answer(to, message)

    def send_image(self, to, _file, caption=None, **_kw):
        return self._answer(to, Message(imageMessage=ImageMessage(caption=caption)))

    def revoke_message(self, chat, _sender, msg_id):
        self.revoked.append((jids.to_str(chat), msg_id))


def _daemon(tmp_path, mode: int = 1, listed: tuple = (), contacts=((A, "Asha"), (B, "Balu"), (C, ""))):
    client = FakeClient([StatusPrivacy(Type=mode, List=list(listed), IsDefault=True)], list(contacts))
    return SimpleNamespace(store=Store(tmp_path / "m.sqlite3"), client=client, status="connected", last_error=None,
                           own_jid=lambda: "919999999999@s.whatsapp.net", lids=SimpleNamespace(to_pn=lambda j: j))


@pytest.mark.parametrize("mode,listed,expected", [
    (1, (), {"privacy": "contacts", "people": 2, "listed": 0}),  # C is not a saved contact
    (2, (A,), {"privacy": "contacts_except", "people": 1, "listed": 1}),
    (3, (C,), {"privacy": "only_share_with", "people": 1, "listed": 1}),
])
def test_audience(tmp_path, mode, listed, expected) -> None:
    assert methods_story.story_audience(_daemon(tmp_path, mode, listed)) == expected


def test_photo_with_caption_is_posted_listed_and_deleted(tmp_path) -> None:
    d = _daemon(tmp_path)
    photo = tmp_path / "p.jpg"
    photo.write_bytes(b"x")
    posted = methods_story.story_post(d, "Hello", str(photo))
    assert d.client.sent[0][0] == "status@broadcast"
    assert (posted["type"], posted["text"], posted["audience"]["people"]) == ("image", "Hello", 2)
    assert [s["id"] for s in methods_story.story_list(d)] == [posted["id"]]

    assert methods_story.story_delete(d, posted["id"])["deleted"] is True
    assert d.client.revoked == [("status@broadcast", posted["id"])]
    assert methods_story.story_list(d) == []


def test_text_story_has_colours(tmp_path) -> None:
    d = _daemon(tmp_path)
    assert methods_story.story_post(d, "Only text")["text"] == "Only text"
    body = d.client.sent[0][1].extendedTextMessage
    assert body.backgroundArgb and body.textArgb and body.backgroundArgb != body.textArgb


def test_refusals_send_nothing(tmp_path) -> None:
    doc = tmp_path / "a.pdf"
    doc.write_bytes(b"x")
    nobody = _daemon(tmp_path, mode=3)
    for d, args, code in ((_daemon(tmp_path), ("t", str(doc)), "bad_kind"), (_daemon(tmp_path), (), "nothing_to_send"),
                          (nobody, ("t",), "no_audience")):
        with pytest.raises(CliError) as err:
            methods_story.story_post(d, *args)
        assert err.value.code == code
        assert d.client.sent == []


def test_cli_calls_existing_daemon_methods(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr("msgcli.whatsapp.cmd_story.call", lambda m, p: calls.append((m, p)) or {})
    for args in (["post", "Hi", "--file", "p.jpg"], ["audience"], ["list"], ["delete", "S1"]):
        assert json.loads(CliRunner().invoke(cli, ["story", *args]).output)["ok"] is True
    assert calls[0] == ("story_post", {"text": "Hi", "path": "p.jpg"})
    assert {m for m, _ in calls} == set(methods_story.METHODS) <= set(all_methods())
