"""Write docs/COMMANDS_WA.md, COMMANDS_TG.md, COMMANDS_MAIL.md and COMMANDS_DRIVE.md from the CLIs' own --help text.

Run after changing any command: .venv\\Scripts\\python scripts\\gen_command_docs.py
The gate's test tests/test_command_docs.py fails when the docs are out of date.
"""
from __future__ import annotations

import sys
from pathlib import Path

import click

from msgcli.drive.app import cli as drive_cli
from msgcli.mail.app import cli as mail_cli
from msgcli.telegram.app import cli as tg_cli
from msgcli.whatsapp.app import cli as wa_cli

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"wa": (wa_cli, ROOT / "docs" / "COMMANDS_WA.md", "WhatsApp"),
           "tg": (tg_cli, ROOT / "docs" / "COMMANDS_TG.md", "Telegram"),
           "mail": (mail_cli, ROOT / "docs" / "COMMANDS_MAIL.md", "Gmail"),
           "drive": (drive_cli, ROOT / "docs" / "COMMANDS_DRIVE.md", "Google Drive")}


def _walk(cmd: click.Command, path: list[str]) -> list[tuple[list[str], click.Command]]:
    found = [(path, cmd)]
    if isinstance(cmd, click.Group):
        for name in sorted(cmd.commands):
            found += _walk(cmd.commands[name], path + [name])
    return found


def render(prog: str) -> str:
    root, _, title = TARGETS[prog]
    lines = [f"# `{prog}` command reference ({title})", "",
             f"Generated from `{prog} --help` by `scripts/gen_command_docs.py`. Do not edit by hand.", ""]
    for path, cmd in _walk(root, [prog]):
        if isinstance(cmd, click.Group) and len(path) == 1:
            continue
        ctx = click.Context(cmd, info_name=" ".join(path), terminal_width=100, max_content_width=100)
        lines += [f"## `{' '.join(path)}`", "", "```text", cmd.get_help(ctx).replace("\r", ""), "```", ""]
    return "\n".join(lines)


def main() -> int:
    for prog, (_, target, _) in TARGETS.items():
        target.write_text(render(prog), encoding="utf-8")
        print(f"wrote {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
