"""Where msgcli keeps its runtime data and how it reads .env settings."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def data_home() -> Path:
    """Root folder for sessions, databases and downloads (MSGCLI_HOME or <project>/data)."""
    home = Path(os.environ.get("MSGCLI_HOME") or PROJECT_ROOT / "data")
    home.mkdir(parents=True, exist_ok=True)
    return home


def service_dir(service: str) -> Path:
    """Per-service data folder, e.g. data/telegram or data/whatsapp."""
    path = data_home() / service
    path.mkdir(parents=True, exist_ok=True)
    return path


def downloads_dir(service: str) -> Path:
    path = service_dir(service) / "downloads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default
