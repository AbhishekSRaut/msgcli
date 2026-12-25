"""Sign-in state, error codes and help text (no network)."""
from __future__ import annotations

import json

import pytest
import requests
from click.testing import CliRunner

from msgcli.core.errors import CliError
from msgcli.drive import connection
from msgcli.drive.app import cli
from .fake_drive import run


def test_help_of_every_command_has_an_example() -> None:
    for name in cli.commands:
        result = CliRunner().invoke(cli, [name, "--help"])
        assert result.exit_code == 0 and "Example:" in result.output, name


def test_not_signed_in(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    status = run("status")
    assert status["ok"] and status["data"]["logged_in"] is False
    assert run("list")["error"]["code"] == "drive_not_logged_in"


def test_expired_sign_in_has_its_own_code(monkeypatch, tmp_path) -> None:
    from google.auth.exceptions import RefreshError
    from google.oauth2.credentials import Credentials

    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    connection.token_path().write_text(json.dumps({
        "token": "t", "refresh_token": "r", "client_id": "c", "client_secret": "s",
        "token_uri": "https://example.invalid", "expiry": "2020-01-01T00:00:00Z"}))

    def refuse(*_):
        raise RefreshError("invalid_grant")

    monkeypatch.setattr(Credentials, "refresh", refuse)
    assert run("list")["error"]["code"] == "drive_login_expired"


def test_refresh_survives_a_token_file_in_use(monkeypatch, tmp_path) -> None:
    from pathlib import Path

    from google.oauth2.credentials import Credentials

    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path))
    connection.token_path().write_text(json.dumps({
        "token": "old", "refresh_token": "r", "client_id": "c", "client_secret": "s",
        "token_uri": "https://example.invalid", "expiry": "2020-01-01T00:00:00Z"}))
    monkeypatch.setattr(Credentials, "refresh", lambda self, _: setattr(self, "token", "new"))

    def in_use(*_):
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "replace", in_use)
    assert connection.credentials().token == "new"
    assert [p.name for p in connection.token_path().parent.iterdir()] == ["token.json"]


def test_login_with_a_wrong_client_file(tmp_path) -> None:
    (tmp_path / "x.json").write_text("{}")
    assert run("login", "--client", str(tmp_path / "x.json"))["error"]["code"] == "bad_client_file"


@pytest.mark.parametrize("status,reason,code", [
    (404, "notFound", "drive_file_not_found"), (401, "authError", "drive_login_expired"),
    (403, "insufficientFilePermissions", "drive_no_permission"), (403, "userRateLimitExceeded", "rate_limited"),
    (429, "rateLimitExceeded", "rate_limited"), (500, "backendError", "drive_unavailable"),
    (400, "badRequest", "drive_error")])
def test_api_errors_become_stable_codes(monkeypatch, status, reason, code) -> None:
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps({"error": {"message": "m", "errors": [{"reason": reason}]}}).encode()
    monkeypatch.setattr(connection, "credentials", lambda: type("C", (), {"token": "t"}))
    monkeypatch.setattr(requests, "request", lambda *a, **k: response)
    with pytest.raises(CliError) as caught:
        connection.request("GET", "/files")
    assert caught.value.code == code
