"""Send one local file to Drive in pieces, so a dropped connection costs one piece and not the whole upload.

A big upload's address is kept in data/drive/uploads. Running the same command again (Google keeps the address for
about a week) continues where the last run stopped.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import sys
import time
from pathlib import Path
from typing import Any

from msgcli.core.errors import CliError
from msgcli.core.paths import service_dir
from msgcli.drive import connection, items

PIECE = 64 * 1024 * 1024  # Drive wants multiples of 256 KB
RETRY_CODES = ("network_error", "rate_limited", "drive_unavailable")
MAX_FAILURES = 12  # in a row, waiting up to 5 minutes between tries: rides out about 40 minutes offline


def send_file(path: Path, metadata: dict[str, Any], file_id: str | None = None) -> dict[str, Any]:
    """Upload path as a new file, or as the new content of file_id. Returns Drive's description of it."""
    before = path.stat()
    size, state = before.st_size, None
    if size > PIECE:
        key = json.dumps([str(path.resolve()), size, before.st_mtime_ns, metadata, file_id], sort_keys=True)
        state = service_dir("drive") / "uploads" / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")
    address = json.loads(state.read_text(encoding="utf-8"))["address"] if state and state.is_file() else None
    sent, done = 0, None
    if address:
        try:
            sent, done = _progress(address, size)
        except CliError as exc:
            if exc.code in RETRY_CODES:
                raise
            address, sent = None, 0  # Google has dropped that upload, so begin again
    if not address:
        address = _start(path, size, metadata, file_id)
        if state:
            state.parent.mkdir(parents=True, exist_ok=True)
            state.write_text(json.dumps({"address": address, "file": str(path)}), encoding="utf-8")
    if done is None:
        done = _send_pieces(path, address, size, sent)
    if state:
        state.unlink(missing_ok=True)
    after = path.stat()
    if (after.st_size, after.st_mtime_ns) != (size, before.st_mtime_ns):
        raise CliError("file_changed", f"{path.name} changed during the upload, so the Drive copy "
                                       f"({done['id']}) may be damaged. Upload it again.")
    return done


def _start(path: Path, size: int, metadata: dict[str, Any], file_id: str | None) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    url = f"{connection.UPLOAD_API}/files" + (f"/{file_id}" if file_id else "")
    response = connection.request(
        "PATCH" if file_id else "POST", url, json=metadata,
        params={"uploadType": "resumable", "supportsAllDrives": "true", "fields": items.FIELDS},
        headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)})
    return response.headers["Location"]


def _read_reply(response: Any) -> tuple[int, dict[str, Any] | None]:
    """(bytes Google has, None) while unfinished (status 308), or (0, file) when the upload is complete."""
    if response.status_code != 308:
        return 0, response.json()
    match = re.fullmatch(r"bytes=0-(\d+)", response.headers.get("Range", ""))
    return (int(match.group(1)) + 1 if match else 0), None


def _progress(address: str, size: int) -> tuple[int, dict[str, Any] | None]:
    return _read_reply(connection.request("PUT", address, data=b"", headers={"Content-Range": f"bytes */{size}"}))


def _send_pieces(path: Path, address: str, size: int, sent: int) -> dict[str, Any]:
    failures, unsure = 0, False
    with path.open("rb") as handle:
        while True:
            try:
                if unsure:  # the last piece may have arrived in part, or in full
                    sent, done = _progress(address, size)
                    unsure = False
                else:
                    handle.seek(sent)
                    piece = handle.read(min(PIECE, size - sent))
                    if size and not piece:
                        raise CliError("file_changed", f"{path.name} became shorter during the upload.")
                    span = {"Content-Range": f"bytes {sent}-{sent + len(piece) - 1}/{size}"} if size else {}
                    before = sent
                    sent, done = _read_reply(connection.request("PUT", address, data=piece, headers=span))
                    if done is not None or sent > before:
                        failures = 0
                    else:
                        raise CliError("drive_unavailable", "Drive accepted none of the last piece.")
            except CliError as exc:
                failures += 1
                if exc.code not in RETRY_CODES or failures > MAX_FAILURES:
                    raise
                unsure = True
                time.sleep(min(2 ** failures, 300))
                continue
            if done is not None:
                return done
            print(f"{path.name}: {sent / 1e9:.2f} of {size / 1e9:.2f} GB", file=sys.stderr, flush=True)
