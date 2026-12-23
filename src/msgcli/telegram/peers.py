"""Turn whatever an agent typed (username, phone, id, link, chat name) into a Telegram entity."""
from __future__ import annotations

import re
from typing import Any

from telethon import TelegramClient, utils

from msgcli.core.errors import CliError

_LINK = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_]+)/?$")


async def resolve(client: TelegramClient, peer: str) -> Any:
    """Accepts: me, @username, username, t.me link, +phone, numeric id, -100 id, or a chat title."""
    text = peer.strip()
    if not text:
        raise CliError("bad_peer", "Empty chat/user name.")
    if text.lower() in ("me", "self", "saved"):
        return await client.get_me()
    link = _LINK.match(text)
    if link:
        text = link.group(1)
    candidates: list[Any] = []
    if re.fullmatch(r"-?\d+", text):
        candidates.append(int(text))
    candidates.append(text)
    for candidate in candidates:
        try:
            return await client.get_entity(candidate)
        except (ValueError, TypeError):
            continue
    return await _by_title(client, text)


async def _by_title(client: TelegramClient, title: str) -> Any:
    wanted = title.casefold()
    partial = []
    async for dialog in client.iter_dialogs():
        name = (dialog.name or "").casefold()
        if name == wanted:
            return dialog.entity
        if wanted in name:
            partial.append(dialog)
    if len(partial) == 1:
        return partial[0].entity
    if partial:
        names = ", ".join(f"{d.name} ({d.id})" for d in partial[:10])
        raise CliError("ambiguous_peer", f"'{title}' matches several chats: {names}. Use the id.")
    raise CliError("peer_not_found", f"No user or chat found for '{title}'.")


def peer_id(entity: Any) -> int:
    return utils.get_peer_id(entity)
