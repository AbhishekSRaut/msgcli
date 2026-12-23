"""The one exception type commands raise to report a clean, coded failure."""
from __future__ import annotations


class CliError(Exception):
    """A failure with a stable machine-readable code (e.g. "not_logged_in")."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message
