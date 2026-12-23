"""`wa listen`: stream live events as JSON lines (one object per line)."""
from __future__ import annotations

import time

import click

from msgcli.core.errors import CliError
from msgcli.core.output import emit_line, fail
from msgcli.whatsapp.rpc_client import call


def register(cli: click.Group) -> None:
    cli.add_command(listen)


@click.command(help="Stream new messages and events as JSON lines until --timeout or Ctrl+C. Event types: "
                    "message, edited, deleted, receipt, status, history_sync, pair_code, paired. "
                    "Example: wa listen --only message --chat 919876543210 --timeout 300 --download")
@click.option("--chat", "chats", multiple=True, help="Only events of this chat (repeatable).")
@click.option("--only", "only", multiple=True, help="Only these event types (repeatable).")
@click.option("--incoming-only", is_flag=True, help="Skip messages you sent.")
@click.option("--timeout", default=0, show_default=True, help="Stop after N seconds (0 = forever).")
@click.option("--download", is_flag=True, help="Download media of new messages; adds 'path'.")
@click.option("--out", help="Download folder.")
def listen(chats: tuple[str, ...], only: tuple[str, ...], incoming_only: bool, timeout: int, download: bool,
           out: str | None) -> None:
    try:
        wanted = {call("resolve", {"chat": c})["jid"] for c in chats}
        cursor = call("events", {"after": 10**12, "timeout": 0})["last"]  # start from now
        emit_line({"event": "ready", "seq": cursor})
        end = time.time() + timeout if timeout else None
        while end is None or time.time() < end:
            wait = 25.0 if end is None else max(0.5, min(25.0, end - time.time()))
            batch = call("events", {"after": cursor, "timeout": wait}, timeout=wait + 30)
            cursor = batch["last"]
            for event in batch["events"]:
                if _keep(event, wanted, set(only), incoming_only):
                    if download and event["event"] == "message" and event["message"].get("media"):
                        msg = event["message"]
                        event["download"] = call("download", {"chat": msg["chat"], "ids": [msg["id"]], "out": out})[0]
                        event["path"] = event["download"].get("path")
                    emit_line(event)
    except CliError as exc:
        fail(exc.code, exc.message)
    except KeyboardInterrupt:
        pass


def _keep(event: dict, wanted: set[str], only: set[str], incoming_only: bool) -> bool:
    if only and event.get("event") not in only:
        return False
    chat = event.get("chat") or (event.get("message") or {}).get("chat")
    if wanted and chat not in wanted:
        return False
    return not (incoming_only and (event.get("message") or {}).get("from_me"))
