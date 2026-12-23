"""Smoke tests verifying --help for the root `tg` group and every command."""
from __future__ import annotations

from click.testing import CliRunner

from msgcli.telegram.app import cli

EXPECTED_COMMANDS = [
    # cmd_account
    "login",
    "logout",
    "whoami",
    "status",
    # cmd_chats
    "chats",
    "resolve",
    "contacts",
    "read",
    "archive",
    "unarchive",
    "mute",
    "delete-chat",
    # cmd_messages
    "messages",
    "get",
    "search",
    "unread",
    "replies",
    # cmd_send
    "send",
    "reply",
    "edit",
    "delete",
    "forward",
    "react",
    "pin",
    "typing",
    "poll",
    "location",
    "contact",
    # cmd_media
    "download",
    "download-all",
    "profile-photo",
    "set-profile",
    # cmd_groups
    "members",
    "join",
    "leave",
    "create-group",
    "create-channel",
    "invite",
    "kick",
    "invite-link",
    "block",
    "unblock",
    # cmd_stream
    "listen",
]


def test_root_help_lists_all_commands() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0, result.output
    for name in EXPECTED_COMMANDS:
        assert name in result.output, f"Command '{name}' missing from root --help"


def test_every_command_help_exits_zero() -> None:
    runner = CliRunner()
    for name in EXPECTED_COMMANDS:
        result = runner.invoke(cli, [name, "--help"])
        assert result.exit_code == 0, f"{name} --help failed: {result.output}"
        assert "Usage:" in result.output
