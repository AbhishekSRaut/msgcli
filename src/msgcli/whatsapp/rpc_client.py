"""CLI side of the daemon link: find (or start) the daemon and call one method."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any

from msgcli.core.errors import CliError
from msgcli.core.paths import env, service_dir

STATE_FILE = "daemon.json"
START_TIMEOUT_S = 30
CONNECT_TIMEOUT_S = 45


def _state() -> dict[str, Any] | None:
    path = service_dir("whatsapp") / STATE_FILE
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _post(state: dict[str, Any], method: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
    body = json.dumps({"method": method, "params": params}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{state['port']}/rpc", data=body,
                                 headers={"X-Token": state["token"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - localhost only
        return json.loads(resp.read().decode("utf-8"))


MANAGED_HINT = "The daemon is run by systemd here: sudo systemctl restart msgcli-wa (status: systemctl status msgcli-wa)"


def managed() -> bool:
    """True on the server, where systemd (not the CLI) starts and stops the daemon."""
    return env("MSGCLI_MANAGED") == "1"


def running() -> dict[str, Any] | None:
    """The daemon's status if it answers, else None."""
    state = _state()
    if not state:
        return None
    try:
        answer = _post(state, "status", {}, timeout=5)
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return answer.get("data") if answer.get("ok") else None


def start(pair_phone: str | None = None) -> dict[str, Any]:
    """Start the daemon in the background (detached) and wait until it answers."""
    if running():
        return running() or {}
    if managed():
        raise CliError("daemon_not_running", MANAGED_HINT)
    args = [sys.executable, "-m", "msgcli.whatsapp.daemon_main"]
    if pair_phone:
        args += ["--pair-phone", pair_phone]
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
    log = open(service_dir("whatsapp") / "daemon.out", "ab")  # noqa: SIM115 - handed to the child
    subprocess.Popen(args, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=flags,
                     start_new_session=os.name != "nt", close_fds=True)
    deadline = time.time() + START_TIMEOUT_S
    while time.time() < deadline:
        time.sleep(0.5)
        status = running()
        if status:
            return status
    raise CliError("daemon_start_failed", f"The WhatsApp daemon did not start. See {service_dir('whatsapp')}\\daemon.out")


def wait_connected(timeout: float = CONNECT_TIMEOUT_S) -> dict[str, Any]:
    deadline = time.time() + timeout
    status = running() or {}
    while time.time() < deadline:
        if status.get("status") in ("connected", "logged_out", "pairing"):
            return status
        time.sleep(0.5)
        status = running() or {}
    return status


def call(method: str, params: dict[str, Any] | None = None, timeout: float = 300, autostart: bool = True) -> Any:
    """Call a daemon method; start the daemon first if needed. Raises CliError on failure."""
    if not running():
        if not autostart:
            raise CliError("daemon_not_running", "The WhatsApp daemon is not running. Run: wa daemon start")
        start()
        wait_connected()
    state = _state()
    if not state:
        raise CliError("daemon_not_running", "The WhatsApp daemon is not running. Run: wa daemon start")
    clean = {k: v for k, v in (params or {}).items() if v is not None}
    try:
        answer = _post(state, method, clean, timeout)
    except (urllib.error.URLError, OSError) as exc:
        raise CliError("daemon_unreachable", f"Could not reach the WhatsApp daemon: {exc}") from exc
    if not answer.get("ok"):
        err = answer.get("error") or {}
        raise CliError(err.get("code", "error"), err.get("message", "unknown error"))
    return answer.get("data")
