"""A stand-in for connection.request: records calls and answers from a list of (method, url part, reply)."""
from __future__ import annotations

import json
from typing import Any

from click.testing import CliRunner

from msgcli.core.errors import CliError
from msgcli.drive.app import cli


class Reply:
    def __init__(self, body: Any = None, content: bytes = b"", headers: dict | None = None,
                 status_code: int = 200):
        self.status_code = status_code
        self.body, self.content, self.headers = body, content, headers or {}

    def json(self) -> Any:
        return self.body

    def iter_content(self, _size: int):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class FakeDrive:
    def __init__(self, *routes: tuple[str, str, Any]):
        self.routes, self.calls = list(routes), []

    def __call__(self, method: str, url: str, **kwargs: Any) -> Reply:
        data = kwargs.get("data")
        if hasattr(data, "read"):
            kwargs["data"] = data.read()
        self.calls.append((method, url, kwargs))
        for want, part, reply in self.routes:
            if want == method and url.endswith(part):
                if isinstance(reply, CliError):
                    raise reply
                return reply if isinstance(reply, Reply) else Reply(reply)
        raise AssertionError(f"unexpected call {method} {url}")

    def sent(self, method: str) -> list[tuple[str, dict]]:
        return [(url, kwargs) for m, url, kwargs in self.calls if m == method]


def item(file_id: str = "A" * 20, name: str = "a.txt", mime: str = "text/plain", **extra: Any) -> dict:
    return {"id": file_id, "name": name, "mimeType": mime, **extra}


def run(*args: str) -> dict:
    return json.loads(CliRunner().invoke(cli, list(args)).output)
