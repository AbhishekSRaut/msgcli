"""Local SQLite copy of WhatsApp chats, contacts and messages.

WhatsApp keeps no server-side history a linked device can query, so the daemon
saves everything it receives (live messages and the history sync sent at
pairing) here, and every read command answers from this file.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

from neonize.proto.Neonize_pb2 import Message as MessageEv

from msgcli.whatsapp import content, jids, protos

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    chat TEXT NOT NULL, id TEXT NOT NULL, sender TEXT, from_me INTEGER, ts INTEGER,
    push_name TEXT, type TEXT, text TEXT, media TEXT, quoted_id TEXT, deleted INTEGER DEFAULT 0,
    raw BLOB, PRIMARY KEY (chat, id));
CREATE INDEX IF NOT EXISTS messages_ts ON messages (ts);
CREATE INDEX IF NOT EXISTS messages_id ON messages (id);
CREATE TABLE IF NOT EXISTS chats (
    jid TEXT PRIMARY KEY, name TEXT, last_ts INTEGER DEFAULT 0, unread INTEGER DEFAULT 0,
    archived INTEGER DEFAULT 0, pinned INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS contacts (jid TEXT PRIMARY KEY, name TEXT, push_name TEXT);
"""
HIDDEN_TYPES = ("reaction", "protocol", "poll_vote")


def seconds(ts: int) -> int:
    """Message timestamps arrive in seconds or milliseconds; store seconds."""
    return ts // 1000 if ts > 10**11 else ts


def iso(ts: int | None) -> str | None:
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat() if ts else None


class Store:
    def __init__(self, path: Path):
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(_SCHEMA)

    def _write(self, sql: str, params: Iterable[Any] = ()) -> None:
        with self._lock:
            self._db.execute(sql, tuple(params))
            self._db.commit()

    def _read(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, tuple(params)).fetchall()

    # ---- writes -------------------------------------------------------
    def save_message(self, ev: MessageEv) -> dict[str, Any]:
        src = ev.Info.MessageSource
        chat = jids.to_str(jids.non_device(src.Chat)) or ""
        body = content.describe(ev.Message)
        ts = seconds(ev.Info.Timestamp)
        row = (chat, ev.Info.ID, jids.to_str(jids.non_device(src.Sender)), int(src.IsFromMe), ts,
               ev.Info.Pushname or None, body["type"], body["text"],
               json.dumps(body["media"]) if body["media"] else None, body["quoted_id"], protos.complete(ev).SerializeToString())
        self._write("INSERT OR REPLACE INTO messages (chat,id,sender,from_me,ts,push_name,type,text,media,"
                    "quoted_id,raw) VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)
        self._write("INSERT INTO chats (jid,last_ts) VALUES (?,?) ON CONFLICT(jid) DO UPDATE SET "
                    "last_ts=MAX(last_ts, excluded.last_ts)", (chat, ts))
        if ev.Info.Pushname and not src.IsFromMe:
            self.save_contact(jids.to_str(jids.non_device(src.Sender)) or "", push_name=ev.Info.Pushname)
        return self._message_dict(self._read("SELECT * FROM messages WHERE chat=? AND id=?", (chat, ev.Info.ID))[0])

    def rename_jid(self, old: str, new: str) -> None:
        """Move every row of one person/chat from jid old to jid new (used for @lid -> phone)."""
        with self._lock:
            db = self._db
            db.execute("UPDATE OR IGNORE messages SET chat=? WHERE chat=?", (new, old))
            db.execute("DELETE FROM messages WHERE chat=?", (old,))
            db.execute("UPDATE messages SET sender=? WHERE sender=?", (new, old))
            row = db.execute("SELECT * FROM chats WHERE jid=?", (old,)).fetchone()
            if row is not None:
                db.execute("INSERT INTO chats (jid,name,last_ts,unread,archived,pinned) VALUES (?,?,?,?,?,?) "
                           "ON CONFLICT(jid) DO UPDATE SET name=COALESCE(name, excluded.name), "
                           "last_ts=MAX(last_ts, excluded.last_ts), unread=unread+excluded.unread",
                           (new, row["name"], row["last_ts"], row["unread"], row["archived"], row["pinned"]))
                db.execute("DELETE FROM chats WHERE jid=?", (old,))
            row = db.execute("SELECT * FROM contacts WHERE jid=?", (old,)).fetchone()
            if row is not None:
                db.execute("INSERT INTO contacts (jid,name,push_name) VALUES (?,?,?) ON CONFLICT(jid) DO UPDATE "
                           "SET name=COALESCE(name, excluded.name), push_name=COALESCE(push_name, excluded.push_name)",
                           (new, row["name"], row["push_name"]))
                db.execute("DELETE FROM contacts WHERE jid=?", (old,))
            db.commit()

    def lid_jids(self) -> list[str]:
        rows = self._read("SELECT jid FROM chats WHERE jid LIKE '%@lid' UNION SELECT DISTINCT sender FROM messages "
                          "WHERE sender LIKE '%@lid' UNION SELECT jid FROM contacts WHERE jid LIKE '%@lid'")
        return [r[0] for r in rows]

    def bump_unread(self, chat: str) -> None:
        self._write("UPDATE chats SET unread=unread+1 WHERE jid=?", (chat,))

    def apply_edit(self, chat: str, msg_id: str, text: str) -> None:
        self._write("UPDATE messages SET text=? WHERE chat=? AND id=?", (text, chat, msg_id))

    def mark_deleted(self, chat: str, msg_id: str) -> None:
        self._write("UPDATE messages SET deleted=1 WHERE chat=? AND id=?", (chat, msg_id))

    def save_chat(self, jid: str, name: str | None = None, last_ts: int = 0, unread: int | None = None,
                  archived: bool | None = None, pinned: bool | None = None) -> None:
        self._write("INSERT INTO chats (jid,name,last_ts) VALUES (?,?,?) ON CONFLICT(jid) DO UPDATE SET "
                    "name=COALESCE(excluded.name, name), last_ts=MAX(last_ts, excluded.last_ts)",
                    (jid, name or None, last_ts))
        for column, value in (("unread", unread), ("archived", archived), ("pinned", pinned)):
            if value is not None:
                self._write(f"UPDATE chats SET {column}=? WHERE jid=?", (int(value), jid))

    def save_contact(self, jid: str, name: str | None = None, push_name: str | None = None) -> None:
        if not jid:
            return
        self._write("INSERT INTO contacts (jid,name,push_name) VALUES (?,?,?) ON CONFLICT(jid) DO UPDATE SET "
                    "name=COALESCE(excluded.name,name), push_name=COALESCE(excluded.push_name,push_name)",
                    (jid, name or None, push_name or None))

    # ---- reads --------------------------------------------------------
    def name_of(self, jid: str | None) -> str | None:
        if not jid:
            return None
        rows = self._read("SELECT c.name AS chat_name, k.name AS contact, k.push_name FROM (SELECT ? AS jid) j "
                          "LEFT JOIN chats c ON c.jid=j.jid LEFT JOIN contacts k ON k.jid=j.jid", (jid,))
        row = rows[0]
        return row["contact"] or row["chat_name"] or row["push_name"]

    def _message_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"], "chat": row["chat"], "chat_name": self.name_of(row["chat"]),
            "sender": row["sender"], "sender_name": "me" if row["from_me"] else (self.name_of(row["sender"])
                                                                               or row["push_name"]),
            "from_me": bool(row["from_me"]), "timestamp": iso(row["ts"]), "type": row["type"],
            "text": row["text"], "media": json.loads(row["media"]) if row["media"] else None,
            "quoted_id": row["quoted_id"], "deleted": bool(row["deleted"]),
        }

    def chats(self, limit: int, kind: str | None = None, unread_only: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM chats WHERE jid NOT LIKE '%@broadcast'"
        if unread_only:
            sql += " AND unread > 0"
        rows = self._read(sql + " ORDER BY pinned DESC, last_ts DESC")
        out = []
        for row in rows:
            if kind and jids.kind(row["jid"]) != kind:
                continue
            last = self.messages(row["jid"], limit=1)
            out.append({"jid": row["jid"], "type": jids.kind(row["jid"]), "name": self.name_of(row["jid"]),
                        "unread": row["unread"], "archived": bool(row["archived"]), "pinned": bool(row["pinned"]),
                        "last_activity": iso(row["last_ts"]), "last_message": last[0] if last else None})
            if len(out) >= limit:
                break
        return out

    def messages(self, chat: str | None = None, limit: int = 50, before: int | None = None,
                 after: int | None = None, query: str | None = None, media_only: bool = False,
                 include_hidden: bool = False) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM messages WHERE 1=1", []
        for cond, value in (("chat=?", chat), ("ts<?", before), ("ts>=?", after)):
            if value is not None:
                sql += f" AND {cond}"
                params.append(value)
        if query:
            sql += " AND text LIKE ?"
            params.append(f"%{query}%")
        if media_only:
            sql += " AND media IS NOT NULL"
        if not include_hidden:
            sql += f" AND type NOT IN ({','.join('?' * len(HIDDEN_TYPES))})"
            params.extend(HIDDEN_TYPES)
        rows = self._read(sql + " ORDER BY ts DESC LIMIT ?", (*params, limit))
        return [self._message_dict(r) for r in reversed(rows)]

    def raw_message(self, msg_id: str, chat: str | None = None) -> MessageEv | None:
        sql, params = "SELECT raw FROM messages WHERE id=?", [msg_id]
        if chat:
            sql += " AND chat=?"
            params.append(chat)
        rows = self._read(sql, params)
        if not rows or not rows[0]["raw"]:
            return None
        ev = MessageEv()
        ev.MergeFromString(rows[0]["raw"])  # no required-field check, unlike FromString
        return protos.complete(ev)

    def message(self, msg_id: str, chat: str | None = None) -> dict[str, Any] | None:
        sql, params = "SELECT * FROM messages WHERE id=?", [msg_id]
        if chat:
            sql += " AND chat=?"
            params.append(chat)
        rows = self._read(sql, params)
        return self._message_dict(rows[0]) if rows else None

    def contacts(self, query: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM contacts", []
        if query:
            sql += " WHERE name LIKE ? OR push_name LIKE ? OR jid LIKE ?"
            params = [f"%{query}%"] * 3
        rows = self._read(sql + " ORDER BY COALESCE(name, push_name, jid) LIMIT ?", (*params, limit))
        return [{"jid": r["jid"], "name": r["name"], "push_name": r["push_name"]} for r in rows]

    def find_by_name(self, name: str) -> list[tuple[str, str]]:
        """(jid, display name) pairs whose contact/chat name contains name."""
        like = f"%{name}%"
        rows = self._read("SELECT jid, name FROM chats WHERE name LIKE ? UNION "
                          "SELECT jid, COALESCE(name, push_name) FROM contacts WHERE name LIKE ? OR push_name LIKE ?",
                          (like, like, like))
        seen: dict[str, str] = {}
        for row in rows:
            seen.setdefault(row["jid"], row["name"] or row["jid"])
        return list(seen.items())

    def stats(self) -> dict[str, int]:
        return {t: self._read(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"] for t in ("messages", "chats", "contacts")}
