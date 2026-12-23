"""Account and daemon commands: login, logout, status, daemon start/stop/restart."""
from __future__ import annotations

import time

import click

from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.whatsapp import rpc_client


def register(cli: click.Group) -> None:
    cli.add_command(login)
    cli.add_command(logout)
    cli.add_command(status)
    cli.add_command(daemon)


@click.command(help="Link this computer as a WhatsApp device with a pairing code. Prints the 8-character code; on "
                    "the phone open WhatsApp > Linked devices > Link a device > Link with phone number instead, "
                    "and type it. Example: wa login --phone 919876543210")
@click.option("--phone", required=True, help="Your WhatsApp number with country code, digits only.")
@click.option("--wait", default=0, show_default=True, help="Seconds to wait for the link to finish (0 = return at once).")
@json_command
def login(phone: str, wait: int) -> dict:
    phone = phone.lstrip("+").replace(" ", "")
    if rpc_client.managed():
        raise CliError("managed_by_systemd", "Re-linking on the server: set MSGCLI_PAIR_PHONE in /opt/msgcli/.env, "
                       "restart msgcli-wa, then read pair_code from `wa status`.")
    current = rpc_client.running()
    if current and current.get("status") == "connected":
        return {"status": "already_logged_in", "me": current.get("me")}
    if current:
        rpc_client.call("shutdown", autostart=False)
        time.sleep(2)
    rpc_client.start(pair_phone=phone)
    deadline = time.time() + 60
    state = rpc_client.running() or {}
    while time.time() < deadline and not state.get("pair_code") and state.get("status") != "connected":
        if state.get("last_error", "") and "pairing failed" in (state.get("last_error") or ""):
            raise CliError("pairing_failed", state["last_error"])
        time.sleep(1)
        state = rpc_client.running() or {}
    if state.get("status") == "connected":
        return {"status": "logged_in", "me": state.get("me")}
    if not state.get("pair_code"):
        raise CliError("no_pair_code", f"No pairing code yet. Status: {state}")
    code = state["pair_code"]
    end = time.time() + wait
    while time.time() < end:
        time.sleep(2)
        state = rpc_client.running() or {}
        if state.get("status") == "connected":
            return {"status": "logged_in", "me": state.get("me")}
    return {"status": "waiting_for_phone", "pair_code": code,
            "next": "Enter the code on the phone, then run: wa status"}


@click.command(help="Unlink this device from WhatsApp (you must log in again afterwards).")
@json_command
def logout() -> dict:
    result = rpc_client.call("logout")
    rpc_client.call("shutdown", autostart=False)
    return result


@click.command(help="Connection state, own number, and local store size. Starts the daemon if needed.")
@click.option("--no-start", is_flag=True, help="Only report; do not start the daemon.")
@json_command
def status(no_start: bool) -> dict:
    state = rpc_client.running()
    if state is None and not no_start:
        rpc_client.start()
        state = rpc_client.wait_connected()
    return state or {"status": "daemon_not_running"}


@click.group(help="Control the background WhatsApp daemon.")
def daemon() -> None:
    pass


@daemon.command("start", help="Start the daemon (no-op if running) and wait for the connection.")
@json_command
def daemon_start() -> dict:
    rpc_client.start()
    return rpc_client.wait_connected()


@daemon.command("stop", help="Stop the daemon. New messages are not saved while it is stopped.")
@json_command
def daemon_stop() -> dict:
    if rpc_client.managed():
        raise CliError("managed_by_systemd", rpc_client.MANAGED_HINT)
    if not rpc_client.running():
        return {"status": "daemon_not_running"}
    rpc_client.call("shutdown", autostart=False)
    for _ in range(20):
        time.sleep(0.5)
        if not rpc_client.running():
            return {"status": "stopped"}
    raise CliError("stop_timeout", "The daemon did not stop within 10 seconds.")


@daemon.command("restart", help="Stop and start the daemon.")
@click.pass_context
def daemon_restart(ctx: click.Context) -> None:
    if rpc_client.managed():
        from msgcli.core.output import fail
        fail("managed_by_systemd", rpc_client.MANAGED_HINT)
    if rpc_client.running():
        rpc_client.call("shutdown", autostart=False)
        time.sleep(3)
    ctx.invoke(daemon_start)
