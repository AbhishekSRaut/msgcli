"""Message text from the command line: "-" means read it from stdin (for long or multi-line text)."""
from __future__ import annotations

import sys


def read_text(value: str | None) -> str | None:
    if value == "-":
        return sys.stdin.buffer.read().decode("utf-8")
    return value
