"""Daemon methods for media: download received files, profile pictures, own profile."""
from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file, safe_name, unique_path
from msgcli.core.paths import downloads_dir
from msgcli.whatsapp import content, jids, targets
from msgcli.whatsapp.daemon import Daemon

_EXT = {"image": ".jpg", "video": ".mp4", "audio": ".ogg", "voice": ".ogg", "sticker": ".webp",
        "video_note": ".mp4", "document": ".bin"}


def _target_dir(d: Daemon, chat: str, out: str | None) -> Path:
    if out:
        return Path(out)
    name = d.store.name_of(chat) or chat.split("@")[0]
    return downloads_dir("whatsapp") / safe_name(f"{name}_{chat.split('@')[0]}")


def _download_one(d: Daemon, msg_id: str, chat_text: str, folder: Path) -> dict[str, Any]:
    ev = d.store.raw_message(msg_id, chat_text)
    if ev is None:
        return {"id": msg_id, "error": "message_not_found"}
    info = content.describe(ev.Message)
    if not info["media"]:
        return {"id": msg_id, "error": "no_media"}
    media = info["media"]
    ext = mimetypes.guess_extension((media.get("mime") or "").split(";")[0]) or _EXT.get(media["kind"], ".bin")
    target = unique_path(folder, media.get("name") or f"{msg_id}{ext}")
    d.client.download_any(content.unwrap(ev.Message), str(target))
    return {"id": msg_id, "path": str(target), "size": target.stat().st_size if target.exists() else None,
            "media": media}


def download(d: Daemon, chat: str, ids: list[str], out: str | None = None) -> list[dict[str, Any]]:
    targets.require_connected(d)
    chat_text = targets.chat_str(d, chat)
    folder = _target_dir(d, chat_text, out)
    results = []
    for msg_id in ids:
        try:
            results.append(_download_one(d, msg_id, chat_text, folder))
        except Exception as exc:  # noqa: BLE001 - report per file, keep going
            results.append({"id": msg_id, "error": f"{type(exc).__name__}: {exc}"})
    return results


def download_all(d: Daemon, chat: str, limit: int = 100, kind: str = "any", after: int | None = None,
                 out: str | None = None) -> dict[str, Any]:
    chat_text = targets.chat_str(d, chat)
    msgs = d.store.messages(chat_text, limit=limit, after=after, media_only=True)
    ids = [m["id"] for m in msgs if kind == "any" or (m["media"] or {}).get("kind") == kind]
    files = download(d, chat_text, ids, out)
    return {"count": sum(1 for f in files if "path" in f), "files": files}


def profile_picture(d: Daemon, chat: str, out: str | None = None) -> dict[str, Any]:
    targets.require_connected(d)
    jid = targets.chat(d, chat)
    pic = d.client.get_profile_picture(jid)
    if not pic.URL:
        return {"jid": jids.to_str(jid), "path": None}
    import urllib.request

    folder = Path(out) if out else downloads_dir("whatsapp") / "profile_pictures"
    target = unique_path(folder, f"{jid.User}.jpg")
    with urllib.request.urlopen(pic.URL, timeout=30) as resp:  # noqa: S310 - WhatsApp CDN URL
        target.write_bytes(resp.read())
    return {"jid": jids.to_str(jid), "path": str(target)}


def set_profile(d: Daemon, name: str | None = None, photo: str | None = None) -> dict[str, Any]:
    targets.require_connected(d)
    if not name and not photo:
        raise CliError("nothing_to_change", "Give --name and/or --photo.")
    done: dict[str, Any] = {}
    if name:
        d.client.set_profile_name(name)
        done["name"] = name
    if photo:
        d.client.set_profile_photo(str(existing_file(photo)))
        done["photo"] = photo
    return done


METHODS = {f.__name__: f for f in (download, download_all, profile_picture, set_profile)}
