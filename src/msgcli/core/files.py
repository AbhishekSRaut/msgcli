"""File-name and media-type decisions shared by both services."""
from __future__ import annotations

import mimetypes
import re
from pathlib import Path

from msgcli.core.errors import CliError

_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def safe_name(name: str, limit: int = 120) -> str:
    cleaned = _UNSAFE.sub("_", name).strip(" .")
    return cleaned[:limit] or "file"


def existing_file(path: str) -> Path:
    file = Path(path).expanduser()
    if not file.is_file():
        raise CliError("file_not_found", f"No such file: {path}")
    return file


def media_kind(path: Path) -> str:
    """Return image, video, audio, sticker or document for a local file."""
    mime = mimetypes.guess_type(path.name)[0] or ""
    if path.suffix.lower() == ".webp":
        return "sticker"
    for kind in ("image", "video", "audio"):
        if mime.startswith(kind + "/"):
            return kind
    return "document"


def unique_path(folder: Path, name: str) -> Path:
    """A path in folder that does not overwrite an existing file."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / safe_name(name)
    stem, suffix, n = target.stem, target.suffix, 1
    while target.exists():
        target = folder / f"{stem}_{n}{suffix}"
        n += 1
    return target
