"""Parse the dates agents pass to --since / --schedule (ISO 8601; naive means UTC)."""
from __future__ import annotations

import datetime as dt

from msgcli.core.errors import CliError


def parse_datetime(text: str) -> dt.datetime:
    """'2026-12-01', '2026-12-01T10:30', '2026-12-01T10:30:00+05:30' -> aware datetime."""
    try:
        value = dt.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise CliError("bad_date", f"Not an ISO date/time: '{text}'. Example: 2026-12-01T10:30") from exc
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def epoch(text: str | None) -> int | None:
    return int(parse_datetime(text).timestamp()) if text else None
