"""Validation tests for `tg send` that must fail before reading credentials or connecting."""
from __future__ import annotations

import json

from click.testing import CliRunner

from msgcli.telegram.app import cli


def test_send_nothing_fails_before_connecting(monkeypatch) -> None:
    def _boom(*_args, **_kwargs):
        raise AssertionError("connection.run should not be called when there is nothing to send")

    monkeypatch.setattr("msgcli.telegram.connection.run", _boom)
    monkeypatch.delenv("TG_API_ID", raising=False)
    monkeypatch.delenv("TG_API_HASH", raising=False)

    runner = CliRunner()
    result = runner.invoke(cli, ["send", "somebody"])

    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "nothing_to_send"
