"""Unit tests for the `wa` CLI commands and cmd_listen._keep."""
from __future__ import annotations

import json

import click
from click.testing import CliRunner

from msgcli.whatsapp.app import cli
from msgcli.whatsapp.cmd_listen import _keep


def _walk_commands(group: click.Group, prefix: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    paths: list[tuple[str, ...]] = []
    for name, cmd in group.commands.items():
        path = (*prefix, name)
        paths.append(path)
        if isinstance(cmd, click.Group):
            paths.extend(_walk_commands(cmd, path))
    return paths


def test_help_for_root_and_every_command() -> None:
    runner = CliRunner()
    root_res = runner.invoke(cli, ["--help"])
    assert root_res.exit_code == 0, root_res.output

    paths = _walk_commands(cli)
    for required in (("daemon",), ("daemon", "start"), ("daemon", "stop"), ("daemon", "restart")):
        assert required in paths

    for path in paths:
        res = runner.invoke(cli, [*path, "--help"])
        assert res.exit_code == 0, f"{' '.join(path)} --help failed: {res.output}"
        assert "Usage:" in res.output


def test_send_nothing_fails_without_daemon_call(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))

    def _boom(*_args, **_kwargs):
        raise AssertionError("cmd_send.call must not be invoked when nothing is provided to send")

    monkeypatch.setattr("msgcli.whatsapp.cmd_send.call", _boom)

    runner = CliRunner()
    res = runner.invoke(cli, ["send", "me"])
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "nothing_to_send"


def test_send_text_passes_link_preview_true(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    calls: list[tuple[str, dict]] = []

    def _fake_call(method: str, params: dict | None = None, **_kwargs):
        calls.append((method, dict(params or {})))
        return {"id": "SENT1"}

    monkeypatch.setattr("msgcli.whatsapp.cmd_send.call", _fake_call)

    runner = CliRunner()
    res = runner.invoke(cli, ["send", "x", "hello"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload == {"ok": True, "data": {"id": "SENT1"}}
    assert calls == [
        ("send_text", {"chat": "x", "text": "hello", "reply_to": None, "link_preview": True}),
    ]


def test_send_multiple_files_caption_only_on_first(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    calls: list[tuple[str, dict]] = []

    def _fake_call(method: str, params: dict | None = None, **_kwargs):
        calls.append((method, dict(params or {})))
        return {"id": f"F{len(calls)}"}

    monkeypatch.setattr("msgcli.whatsapp.cmd_send.call", _fake_call)

    runner = CliRunner()
    res = runner.invoke(cli, ["send", "x", "cap", "--file", "a.jpg", "--file", "b.pdf"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload["ok"] is True
    assert len(calls) == 2
    assert calls[0][0] == "send_file"
    assert calls[0][1]["path"] == "a.jpg"
    assert calls[0][1]["caption"] == "cap"
    assert calls[1][0] == "send_file"
    assert calls[1][1]["path"] == "b.pdf"
    assert calls[1][1]["caption"] is None


def test_messages_since_passes_utc_epoch(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    calls: list[tuple[str, dict]] = []

    def _fake_call(method: str, params: dict | None = None, **_kwargs):
        calls.append((method, dict(params or {})))
        return []

    monkeypatch.setattr("msgcli.whatsapp.cmd_read.call", _fake_call)

    runner = CliRunner()
    # 2026-12-01T00:00:00Z is 1796083200 (2025-12-01T00:00:00Z is 1764547200).
    res = runner.invoke(cli, ["messages", "x", "--since", "2026-12-01"])
    assert res.exit_code == 0, res.output
    assert len(calls) == 1
    assert calls[0][0] == "messages"
    assert calls[0][1]["after"] == 1796083200


def test_cmd_listen_keep_filters() -> None:
    ev_in = {"event": "message", "message": {"chat": "111@s.whatsapp.net", "from_me": False}}
    ev_out = {"event": "message", "message": {"chat": "111@s.whatsapp.net", "from_me": True}}
    ev_other_chat = {"event": "message", "message": {"chat": "222@s.whatsapp.net", "from_me": False}}
    ev_receipt = {"event": "receipt", "chat": "111@s.whatsapp.net"}

    assert _keep(ev_in, set(), set(), False) is True
    assert _keep(ev_in, {"111@s.whatsapp.net"}, {"message"}, True) is True
    assert _keep(ev_out, set(), set(), True) is False
    assert _keep(ev_out, set(), set(), False) is True
    assert _keep(ev_other_chat, {"111@s.whatsapp.net"}, set(), False) is False
    assert _keep(ev_receipt, {"111@s.whatsapp.net"}, {"message"}, False) is False
    assert _keep(ev_receipt, {"111@s.whatsapp.net"}, {"receipt"}, True) is True


def test_managed_mode_refuses_to_spawn_daemon(monkeypatch) -> None:
    import pytest

    from msgcli.core.errors import CliError
    from msgcli.whatsapp import rpc_client

    monkeypatch.setenv("MSGCLI_MANAGED", "1")
    monkeypatch.setattr(rpc_client, "running", lambda: None)
    monkeypatch.setattr(rpc_client.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    with pytest.raises(CliError) as err:
        rpc_client.start()
    assert err.value.code == "daemon_not_running"
