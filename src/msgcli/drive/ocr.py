"""Read the text in a picture with Google's OCR: Drive turns the picture into a temporary Google Doc.

The temporary Doc is deleted for good right after its text is read. One left behind by a crash carries our private
mark, and the next run removes it once it is a day old. Nothing else in the owner's Drive is ever deleted here.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
import uuid
from typing import Any

from msgcli.core.errors import CliError
from msgcli.drive import connection, items
from msgcli.drive.transfer import RETRY_CODES

DOC = "application/vnd.google-apps.document"
MARK = {"msgcli": "ocr-temp"}
TRIES = 5


def _request(method: str, url: str, **kwargs: Any) -> Any:
    for attempt in range(1, TRIES + 1):
        try:
            return connection.request(method, url, **kwargs)
        except CliError as exc:
            if exc.code not in RETRY_CODES or attempt == TRIES:
                raise
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def read_picture(jpeg: bytes, language: str | None = None) -> str:
    border = uuid.uuid4().hex
    about = json.dumps({"name": "msgcli OCR (temporary)", "mimeType": DOC, "appProperties": MARK})
    body = (f"--{border}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{about}\r\n"
            f"--{border}\r\nContent-Type: image/jpeg\r\n\r\n").encode() + jpeg + f"\r\n--{border}--".encode()
    params = {"uploadType": "multipart", "fields": "id", **({"ocrLanguage": language} if language else {})}
    created = _request("POST", f"{connection.UPLOAD_API}/files", params=params, data=body,
                       headers={"Content-Type": f"multipart/related; boundary={border}"}).json()["id"]
    try:
        raw = _request("GET", f"/files/{created}/export", params={"mimeType": "text/plain"}).content
    finally:
        _delete(created)
    # Drive writes a line of underscores where the picture sits in the Doc.
    return re.sub(r"\A\s*_{8,}\s*", "", raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")).strip()


def _delete(file_id: str) -> None:
    try:
        connection.request("DELETE", f"/files/{file_id}")
    except CliError:
        pass  # remove_leftovers takes it later; the text is what matters now


def remove_leftovers() -> None:
    day_ago = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).isoformat(timespec="seconds")
    key, value = next(iter(MARK.items()))
    query = (f"appProperties has {{ key={items.quote(key)} and value={items.quote(value)} }} "
             f"and createdTime < '{day_ago}' and mimeType = '{DOC}'")
    for left in items.search(query, 100, order=None):
        _delete(left["id"])
