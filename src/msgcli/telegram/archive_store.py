"""SQLite archive of every Telegram message the archiver service sees (text + media info, never files).

Telegram keeps history on its servers, but edits and deletes erase it there. The archive keeps
the original text, every edit's latest text, and marks deletions instead of losing them.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    chat_id INTEGER NOT NULL, id INTEGER NOT NULL, date TEXT, chat_name TEXT, sender_id INTEGER,
    sender_name TEXT, out INTEGER, text TEXT, original_text TEXT, media TEXT, reply_to INTEGER,
    edit_date TEXT, deleted INTEGER DEFAULT 0, PRIMARY KEY (chat_id, id));
CREATE INDEX IF NOT EXISTS tg_messages_date ON messages (date);
"""


class ArchiveStore:
    def __init__(self, path: Path):
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(_SCHEMA)

    def save(self, msg: dict[str, Any], chat_name: str | None) -> None:
        """msg is serialize.message(); an existing row keeps its original_text."""
        sender = msg.get("sender") or {}
        with self._lock:
            self._db.execute(
                "INSERT INTO messages (chat_id,id,date,chat_name,sender_id,sender_name,out,text,original_text,"
                "media,reply_to,edit_date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(chat_id,id) DO UPDATE SET "
                "text=excluded.text, media=COALESCE(excluded.media, media), edit_date=excluded.edit_date, "
                "chat_name=COALESCE(excluded.chat_name, chat_name)",
                (msg["chat_id"], msg["id"], _iso(msg.get("date")), chat_name, msg.get("sender_id"),
                 sender.get("name"), int(bool(msg.get("out"))), msg.get("text") or "", msg.get("text") or "",
                 json.dumps(msg["media"]) if msg.get("media") else None, msg.get("reply_to"),
                 _iso(msg.get("edit_date"))))
            self._db.commit()

    def mark_deleted(self, chat_id: int | None, ids: list[int]) -> None:
        with self._lock:
            for msg_id in ids:
                if chat_id is None:  # private chats/basic groups: Telegram doesn't say which chat
                    self._db.execute("UPDATE messages SET deleted=1 WHERE id=? AND chat_id > 0", (msg_id,))
                else:
                    self._db.execute("UPDATE messages SET deleted=1 WHERE chat_id=? AND id=?", (chat_id, msg_id))
            self._db.commit()

    def search(self, chat_id: int | None = None, query: str | None = None, since: str | None = None,
               deleted_only: bool = False, limit: int = 50) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM messages WHERE 1=1", []
        if chat_id is not None:
            sql += " AND chat_id=?"
            params.append(chat_id)
        if query:
            sql += " AND (text LIKE ? OR original_text LIKE ?)"
            params += [f"%{query}%", f"%{query}%"]
        if since:
            sql += " AND date >= ?"
            params.append(since)
        if deleted_only:
            sql += " AND deleted=1"
        with self._lock:
            rows = self._db.execute(sql + " ORDER BY date DESC LIMIT ?", (*params, limit)).fetchall()
        return [_row(r) for r in reversed(rows)]

    def stats(self) -> dict[str, int]:
        with self._lock:
            row = self._db.execute("SELECT COUNT(*) AS n, COUNT(DISTINCT chat_id) AS chats, "
                                   "SUM(deleted) AS deleted FROM messages").fetchone()
        return {"messages": row["n"], "chats": row["chats"], "deleted": row["deleted"] or 0}


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _row(r: sqlite3.Row) -> dict[str, Any]:
    return {"chat_id": r["chat_id"], "chat_name": r["chat_name"], "id": r["id"], "date": r["date"],
            "sender_id": r["sender_id"], "sender_name": r["sender_name"], "out": bool(r["out"]),
            "text": r["text"], "original_text": r["original_text"] if r["original_text"] != r["text"] else None,
            "media": json.loads(r["media"]) if r["media"] else None, "reply_to": r["reply_to"],
            "edit_date": r["edit_date"], "deleted": bool(r["deleted"])}


def record_sent(result: Any) -> Any:
    """Save what `tg` itself sent/edited (Telegram never echoes it to the archiver, which shares
    this login). Never fails the command: archiving is best effort. Returns result unchanged."""
    try:
        from msgcli.core.paths import service_dir

        store = ArchiveStore(service_dir("telegram") / "archive.sqlite3")
        for msg in result if isinstance(result, list) else [result]:
            if isinstance(msg, dict) and "chat_id" in msg and "id" in msg:
                store.save(msg, None)
    except Exception:  # noqa: BLE001
        pass
    return result


def record_deleted(chat_id: int, ids: list[int]) -> None:
    try:
        from msgcli.core.paths import service_dir

        ArchiveStore(service_dir("telegram") / "archive.sqlite3").mark_deleted(chat_id, ids)
    except Exception:  # noqa: BLE001
        pass
