"""Drive files as dicts, and turning what the user typed (id, link or name) into one file."""
from __future__ import annotations

import re
from typing import Any

from msgcli.core.errors import CliError
from msgcli.drive import connection

FOLDER = "application/vnd.google-apps.folder"
FIELDS = ("id,name,mimeType,size,createdTime,modifiedTime,parents,trashed,shared,starred,webViewLink,"
          "owners(emailAddress)")
_ID = re.compile(r"[A-Za-z0-9_-]{15,}")
_LINK = re.compile(r"(?:/d/|/folders/|[?&]id=)([A-Za-z0-9_-]{15,})")


def quote(text: str) -> str:
    """A text value inside a Drive search query."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def describe(raw: dict[str, Any]) -> dict[str, Any]:
    size = raw.get("size")
    return {
        "id": raw["id"], "name": raw.get("name"), "mime": raw.get("mimeType"),
        "is_folder": raw.get("mimeType") == FOLDER, "size": int(size) if size is not None else None,
        "modified": raw.get("modifiedTime"), "created": raw.get("createdTime"),
        "parents": raw.get("parents", []), "owners": [o.get("emailAddress") for o in raw.get("owners", [])],
        "shared": raw.get("shared", False), "starred": raw.get("starred", False),
        "trashed": raw.get("trashed", False), "link": raw.get("webViewLink"),
    }


def get(file_id: str) -> dict[str, Any]:
    return connection.request("GET", f"/files/{file_id}", params={"fields": FIELDS}).json()


def search(query: str, limit: int, order: str | None = "modifiedTime desc") -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    params: dict[str, Any] = {"q": query, "fields": f"nextPageToken,files({FIELDS})",
                              "includeItemsFromAllDrives": "true"}
    if order:
        params["orderBy"] = order
    while len(found) < limit:
        params["pageSize"] = min(limit - len(found), 1000)
        page = connection.request("GET", "/files", params=params).json()
        found += page.get("files", [])
        if not page.get("nextPageToken"):
            break
        params["pageToken"] = page["nextPageToken"]
    return found[:limit]


def resolve(ref: str, folder: bool = False, trashed: bool = False) -> dict[str, Any]:
    """Find the one file meant by an id, a Drive link, an exact name, or "root" (My Drive)."""
    link = _LINK.search(ref) if "://" in ref else None
    if "://" in ref and link is None:
        raise CliError("bad_drive_link", "No file id in that link.")
    item = None
    if link or ref == "root" or _ID.fullmatch(ref):
        try:
            item = get(link.group(1) if link else ref)
        except CliError as exc:
            if link or ref == "root" or exc.code != "drive_file_not_found":
                raise
    if item is None:
        query = f"name = {quote(ref)} and trashed = {str(trashed).lower()}"
        if folder:
            query += f" and mimeType = '{FOLDER}'"
        matches = search(query, 10)
        if not matches:
            raise CliError("drive_file_not_found", f"No {'folder' if folder else 'file'} named {ref!r} in Drive.")
        if len(matches) > 1:
            listed = "; ".join(f"{m['name']} [{m['id']}] modified {m.get('modifiedTime')}" for m in matches)
            raise CliError("ambiguous_file", f"Several matches, use the id: {listed}")
        item = matches[0]
    if folder and item.get("mimeType") != FOLDER:
        raise CliError("not_a_folder", f"{item.get('name')!r} is not a folder.")
    return item
