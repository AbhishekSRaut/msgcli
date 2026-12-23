"""Account commands: login (two non-interactive steps), logout, whoami, status."""
from __future__ import annotations

import json

import click
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

from msgcli.core.errors import CliError
from msgcli.core.output import json_command
from msgcli.core.paths import service_dir
from msgcli.telegram import connection, serialize

_PENDING = "login_pending.json"


def register(cli: click.Group) -> None:
    cli.add_command(login)
    cli.add_command(logout)
    cli.add_command(whoami)
    cli.add_command(status)


@click.command(help="Log in. Step 1: tg login --phone +91XXXXXXXXXX (sends a code). "
               "Step 2: tg login --phone +91XXXXXXXXXX --code 12345 [--password 2FA].")
@click.option("--phone", required=True, help="Phone number in international format.")
@click.option("--code", help="Login code Telegram sent you (step 2).")
@click.option("--password", help="Two-step verification password, if the account has one.")
@json_command
def login(phone: str, code: str | None, password: str | None) -> dict:
    pending = service_dir("telegram") / _PENDING

    async def body(client: TelegramClient) -> dict:
        if await client.is_user_authorized():
            return {"status": "already_logged_in", "me": serialize.entity(await client.get_me())}
        if not code and not password:
            sent = await client.send_code_request(phone)
            pending.write_text(json.dumps({"phone": phone, "hash": sent.phone_code_hash}))
            return {"status": "code_sent", "next": f"tg login --phone {phone} --code <code>"}
        try:
            if code:
                saved = json.loads(pending.read_text()) if pending.exists() else {}
                await client.sign_in(phone, code, phone_code_hash=saved.get("hash"))
            else:
                await client.sign_in(password=password)
        except SessionPasswordNeededError:
            if not password:
                return {"status": "password_needed", "next": f"tg login --phone {phone} --password <2FA password>"}
            await client.sign_in(password=password)
        pending.unlink(missing_ok=True)
        return {"status": "logged_in", "me": serialize.entity(await client.get_me())}

    return connection.run(body, need_login=False)


@click.command(help="Log out and invalidate this session on Telegram's side.")
@json_command
def logout() -> dict:
    async def body(client: TelegramClient) -> dict:
        await client.log_out()
        return {"status": "logged_out"}

    return connection.run(body)


@click.command(help="Show the logged-in account.")
@json_command
def whoami() -> dict:
    async def body(client: TelegramClient) -> dict:
        return serialize.entity(await client.get_me())

    return connection.run(body)


@click.command(help="Check configuration and whether the session is logged in (never fails).")
@json_command
def status() -> dict:
    path = connection.session_path()
    info: dict = {"session_file": str(path), "session_exists": path.exists()}

    async def body(client: TelegramClient) -> dict:
        authorized = await client.is_user_authorized()
        me = serialize.entity(await client.get_me()) if authorized else None
        return {"logged_in": authorized, "me": me}

    try:
        info.update(connection.run(body, need_login=False))
    except CliError as exc:
        info.update(logged_in=False, problem=exc.code, message=exc.message)
    return info
