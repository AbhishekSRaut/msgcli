"""One JSON shape for every command, so an agent can always parse the result.

Success: {"ok": true, "data": ...}            exit code 0
Failure: {"ok": false, "error": {"code", "message"}}  exit code 1 (2 for usage errors)
Streams (listen/watch) print one JSON object per line instead.
"""
from __future__ import annotations

import base64
import datetime as _dt
import enum
import functools
import json
import sys
from pathlib import Path
from typing import Any, Callable

import click

from msgcli.core.errors import CliError


def _configure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


_configure_stdout()


def _default(value: Any) -> Any:
    if isinstance(value, (_dt.datetime, _dt.date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return base64.b64encode(value).decode()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, enum.Enum):
        return value.name
    if isinstance(value, (set, tuple)):
        return list(value)
    return str(value)


def to_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, default=_default)


def emit(data: Any) -> None:
    click.echo(to_json({"ok": True, "data": data}))


def emit_line(event: Any) -> None:
    """Print one event of a stream and flush at once (for listen/watch)."""
    click.echo(to_json(event))
    sys.stdout.flush()


def fail(code: str, message: str, exit_code: int = 1) -> None:
    click.echo(to_json({"ok": False, "error": {"code": code, "message": message}}))
    sys.exit(exit_code)


def json_command(func: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap a click callback: print its return value as JSON, turn errors into JSON."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> None:
        try:
            result = func(*args, **kwargs)
        except CliError as exc:
            fail(exc.code, exc.message)
        except KeyboardInterrupt:
            fail("interrupted", "Stopped by the user.")
        except Exception as exc:  # noqa: BLE001 - every failure must reach the agent as JSON
            fail(type(exc).__name__, str(exc) or repr(exc))
        else:
            if result is not None:
                emit(result)

    return wrapper
