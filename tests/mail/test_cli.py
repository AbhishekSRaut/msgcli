"""CLI surface, validation, alias, and credential tests (no network)."""
from __future__ import annotations

import json

from click.testing import CliRunner

from msgcli.mail import connection
from msgcli.mail.app import cli


def _forbid_network(monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise AssertionError("network must not be called")

    monkeypatch.setattr(connection, "imap", boom)
    monkeypatch.setattr(connection, "smtp", boom)


def test_help_for_root_and_every_command() -> None:
    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0, res.output
    for name in sorted(cli.commands):
        sub = runner.invoke(cli, [name, "--help"])
        assert sub.exit_code == 0, f"{name} --help failed: {sub.output}"
        assert "Example:" in sub.output, f"{name} --help missing Example"


def test_send_no_to_fails_before_network(monkeypatch) -> None:
    _forbid_network(monkeypatch)
    runner = CliRunner()
    res = runner.invoke(cli, ["send", "--subject", "Hi", "body"])
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "bad_mail"


def test_send_missing_subject_and_body_fails_before_network(monkeypatch) -> None:
    _forbid_network(monkeypatch)
    runner = CliRunner()
    res = runner.invoke(cli, ["send", "--to", "alice@example.com"])
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "bad_mail"


def test_send_missing_attach_file_fails_before_network(monkeypatch, tmp_path) -> None:
    _forbid_network(monkeypatch)
    missing = tmp_path / "does_not_exist.pdf"
    runner = CliRunner()
    res = runner.invoke(
        cli,
        ["send", "--to", "alice@example.com", "--subject", "Hi", "see file", "--attach", str(missing)],
    )
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "file_not_found"


def test_missing_credentials_error(monkeypatch) -> None:
    monkeypatch.setenv("GMAIL_ADDRESS", "")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "")
    _forbid_network(monkeypatch)
    runner = CliRunner()
    res = runner.invoke(cli, ["send", "--to", "alice@example.com", "--subject", "Hi", "hello"])
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "missing_mail_credentials"


def test_folder_aliases_resolve() -> None:
    assert connection.resolve_folder("inbox") == "INBOX"
    assert connection.resolve_folder("SENT") == "[Gmail]/Sent Mail"
    assert connection.resolve_folder("sent") == "[Gmail]/Sent Mail"
    assert connection.resolve_folder("all") == "[Gmail]/All Mail"
    assert connection.resolve_folder("trash") == "[Gmail]/Trash"
    assert connection.resolve_folder("spam") == "[Gmail]/Spam"
    assert connection.resolve_folder("drafts") == "[Gmail]/Drafts"
    assert connection.resolve_folder("starred") == "[Gmail]/Starred"
    assert connection.resolve_folder("important") == "[Gmail]/Important"
    assert connection.resolve_folder("MyLabel") == "MyLabel"


def test_mark_requires_exactly_one_flag(monkeypatch) -> None:
    _forbid_network(monkeypatch)
    runner = CliRunner()
    res = runner.invoke(cli, ["mark", "5"])
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "bad_flag"

    res_two = runner.invoke(cli, ["mark", "5", "--read", "--star"])
    assert res_two.exit_code == 1
    payload_two = json.loads(res_two.output)
    assert payload_two["ok"] is False
    assert payload_two["error"]["code"] == "bad_flag"
