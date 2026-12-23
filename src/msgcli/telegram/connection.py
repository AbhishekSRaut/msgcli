"""Open the Telethon client for one command, one process at a time.

Every short command takes a cross-process lock on the session file, so two
agents running `tg` at once never corrupt the SQLite session. Long streams
(`tg listen`) copy the session into memory instead and do not hold the lock.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable

from filelock import FileLock, Timeout
from telethon import TelegramClient
from telethon.sessions import StringSession

from msgcli.core.errors import CliError
from msgcli.core.paths import PROJECT_ROOT, env, service_dir

LOCK_TIMEOUT_S = 120


def session_path() -> Path:
    return Path(env("TG_SESSION") or PROJECT_ROOT / "tg.session")


def _credentials() -> tuple[int, str]:
    api_id, api_hash = env("TG_API_ID"), env("TG_API_HASH")
    if not api_id or not api_hash:
        raise CliError("missing_api_credentials", f"Set TG_API_ID and TG_API_HASH in {PROJECT_ROOT / '.env'}.")
    try:
        return int(api_id), api_hash
    except ValueError as exc:
        raise CliError("missing_api_credentials", "TG_API_ID must be a number.") from exc


def _client(session: Any) -> TelegramClient:
    api_id, api_hash = _credentials()
    return TelegramClient(session, api_id, api_hash, device_model="msgcli", app_version="0.1", system_version="CLI")


async def _guarded(client: TelegramClient, body: Callable[[TelegramClient], Awaitable[Any]], need_login: bool) -> Any:
    await client.connect()
    try:
        if need_login and not await client.is_user_authorized():
            raise CliError("not_logged_in", "Telegram session is not logged in. Run: tg login")
        return await body(client)
    finally:
        await client.disconnect()


def run(body: Callable[[TelegramClient], Awaitable[Any]], need_login: bool = True) -> Any:
    """Run body(client) with the session locked; returns body's result."""
    path = session_path()
    lock = FileLock(str(service_dir("telegram") / "session.lock"))
    try:
        with lock.acquire(timeout=LOCK_TIMEOUT_S):
            return asyncio.run(_guarded(_client(str(path)), body, need_login))
    except Timeout as exc:
        raise CliError("session_busy", "Another tg command held the session for too long.") from exc


def run_with_updates(body: Callable[[TelegramClient], Awaitable[Any]]) -> Any:
    """For the always-on archiver: like run_unlocked_copy, but keeps the update state
    (pts) between restarts in data/telegram/archiver.session so catch_up() can fetch
    what arrived while it was down. The main session file is never held open."""
    path = session_path()
    if not path.exists():
        raise CliError("not_logged_in", "No Telegram session file. Run: tg login")
    from telethon.sessions import SQLiteSession

    own = service_dir("telegram") / "archiver.session"
    if not own.exists():
        with FileLock(str(service_dir("telegram") / "session.lock")).acquire(timeout=LOCK_TIMEOUT_S):
            import shutil

            shutil.copyfile(path, own)
    return asyncio.run(_guarded(_client(SQLiteSession(str(own))), body, need_login=True))


def run_unlocked_copy(body: Callable[[TelegramClient], Awaitable[Any]]) -> Any:
    """Run body(client) on an in-memory copy of the session (for long streams)."""
    from telethon.sessions import SQLiteSession

    path = session_path()
    if not path.exists():
        raise CliError("not_logged_in", "No Telegram session file. Run: tg login")
    with FileLock(str(service_dir("telegram") / "session.lock")).acquire(timeout=LOCK_TIMEOUT_S):
        disk = SQLiteSession(str(path))
        copy = StringSession.save(disk)  # type: ignore[arg-type]
        disk.close()
    return asyncio.run(_guarded(_client(StringSession(copy)), body, need_login=True))
