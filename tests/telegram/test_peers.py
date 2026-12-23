"""Unit tests for msgcli.telegram.peers.resolve using a fake async client."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, AsyncIterator

import pytest

from msgcli.core.errors import CliError
from msgcli.telegram import peers


@dataclass
class _FakeDialog:
    id: int
    name: str
    entity: Any


class _FakeClient:
    def __init__(
        self,
        *,
        me: Any = None,
        entities: dict[Any, Any] | None = None,
        dialogs: list[_FakeDialog] | None = None,
    ) -> None:
        self._me = me or {"id": 1, "name": "Owner"}
        self._entities = entities or {}
        self._dialogs = dialogs or []
        self.requested: list[Any] = []

    async def get_me(self) -> Any:
        return self._me

    async def get_entity(self, target: Any) -> Any:
        self.requested.append(target)
        if target in self._entities:
            return self._entities[target]
        raise ValueError(f"Could not find entity for {target!r}")

    async def iter_dialogs(self) -> AsyncIterator[_FakeDialog]:
        for dialog in self._dialogs:
            yield dialog


def test_resolve_me() -> None:
    client = _FakeClient(me={"id": 42, "name": "Me"})
    assert asyncio.run(peers.resolve(client, "me")) == {"id": 42, "name": "Me"}


def test_resolve_tme_link() -> None:
    entity = {"id": 100, "username": "telegram"}
    client = _FakeClient(entities={"telegram": entity})
    assert asyncio.run(peers.resolve(client, "https://t.me/telegram")) == entity
    assert client.requested == ["telegram"]


def test_resolve_numeric_id() -> None:
    entity = {"id": -1001234567890, "title": "My Group"}
    client = _FakeClient(entities={-1001234567890: entity})
    assert asyncio.run(peers.resolve(client, "-1001234567890")) == entity
    assert client.requested[0] == -1001234567890


def test_resolve_exact_title() -> None:
    entity = {"id": 200, "title": "Project Alpha"}
    client = _FakeClient(
        dialogs=[
            _FakeDialog(id=200, name="Project Alpha", entity=entity),
            _FakeDialog(id=201, name="Project Alpha Beta", entity={"id": 201}),
        ]
    )
    assert asyncio.run(peers.resolve(client, "project alpha")) == entity


def test_resolve_ambiguous_title_raises() -> None:
    client = _FakeClient(
        dialogs=[
            _FakeDialog(id=1, name="Team Backend", entity={"id": 1}),
            _FakeDialog(id=2, name="Team Frontend", entity={"id": 2}),
        ]
    )
    with pytest.raises(CliError) as exc_info:
        asyncio.run(peers.resolve(client, "Team"))
    assert exc_info.value.code == "ambiguous_peer"


def test_resolve_not_found_raises() -> None:
    client = _FakeClient(
        dialogs=[_FakeDialog(id=1, name="General", entity={"id": 1})],
    )
    with pytest.raises(CliError) as exc_info:
        asyncio.run(peers.resolve(client, "Nonexistent Chat"))
    assert exc_info.value.code == "peer_not_found"
