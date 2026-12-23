"""The WhatsApp daemon: one long-running process that owns the linked-device session.

It connects with neonize, saves every message into the store, keeps a short
event log for `wa listen`, and answers CLI calls over a localhost HTTP port
(see rpc_server.py). Run it with `wa daemon start` (or any wa command starts it).
"""
from __future__ import annotations

import collections
import logging
import os
import threading
import time
from typing import Any

from neonize.client import NewClient
from neonize.events import (AppStateEv, AppStateSyncCompleteEv, ConnectedEv, ContactSyncEv, DisconnectedEv,
                            HistorySyncEv, LoggedOutEv, MessageEv,
                            PairStatusEv, ReceiptEv)

from msgcli.core.paths import service_dir
from msgcli.whatsapp import content, jids
from msgcli.whatsapp.history import save_history
from msgcli.whatsapp.lid import LidResolver
from msgcli.whatsapp.saved_names import SavedNames
from msgcli.whatsapp.store import Store

log = logging.getLogger("msgcli.wa")
EVENT_BUFFER = 2000


class Daemon:
    def __init__(self, pair_phone: str | None = None):
        self.folder = service_dir("whatsapp")
        self.store = Store(self.folder / "messages.sqlite3")
        self.client = NewClient(str(self.folder / "session.sqlite3"))
        self.lids = LidResolver(self.client, self.store)
        self.saved_names = SavedNames(self.store, self.folder / "session.sqlite3", self.lids)
        self.pair_phone = pair_phone
        self.status = "starting"
        self.pair_code: str | None = None
        self.last_error: str | None = None
        self.started = time.time()
        self.events: collections.deque[tuple[int, dict[str, Any]]] = collections.deque(maxlen=EVENT_BUFFER)
        self._seq = 0
        self._cond = threading.Condition()
        self._register_handlers()

    # ---- identity -----------------------------------------------------
    def own_jid(self) -> str | None:
        me = self.client.me
        if me is not None and me.JID.User:
            return jids.to_str(jids.non_device(me.JID))
        return None

    # ---- event log for `wa listen` -------------------------------------
    def publish(self, event: dict[str, Any]) -> None:
        with self._cond:
            self._seq += 1
            self.events.append((self._seq, event))
            self._cond.notify_all()

    def events_after(self, seq: int, timeout: float) -> tuple[int, list[dict[str, Any]]]:
        deadline = time.time() + timeout
        with self._cond:
            while self._seq <= seq and time.time() < deadline:
                self._cond.wait(max(0.0, deadline - time.time()))
            items = [dict(ev, seq=n) for n, ev in self.events if n > seq]
            return self._seq, items

    # ---- neonize callbacks --------------------------------------------
    def _register_handlers(self) -> None:
        client = self.client
        client.event.qr(self._on_qr)
        client.event(ConnectedEv)(self._on_connected)
        client.event(DisconnectedEv)(lambda _c, _e: self._set_status("disconnected"))
        client.event(LoggedOutEv)(self._on_logged_out)
        client.event(PairStatusEv)(self._on_pair_status)
        client.event(MessageEv)(self._on_message)
        client.event(HistorySyncEv)(self._on_history)
        client.event(ReceiptEv)(self._on_receipt)
        for kind in (AppStateEv, AppStateSyncCompleteEv, ContactSyncEv):
            client.event(kind)(lambda _c, _e: self.saved_names.soon())

    def _set_status(self, status: str) -> None:
        self.status = status
        self.publish({"event": "status", "status": status})

    def _on_qr(self, _client: NewClient, _data: bytes) -> None:
        if self.status == "pairing":
            return  # QR refreshes every ~20s; the pairing code stays valid meanwhile
        self.status = "pairing"
        if not self.pair_phone:
            self.last_error = "Not linked. Run: wa login --phone <your number with country code>"
            return
        threading.Thread(target=self._request_code, daemon=True).start()

    def _request_code(self) -> None:
        try:
            self.pair_code = self.client.PairPhone(self.pair_phone, show_push_notification=True)
            self.publish({"event": "pair_code", "code": self.pair_code})
        except Exception as exc:  # noqa: BLE001 - reported through `wa status`
            self.last_error = f"pairing failed: {exc}"

    def _on_pair_status(self, _client: NewClient, ev: Any) -> None:
        self.pair_code = None
        self.publish({"event": "paired", "jid": jids.to_str(ev.ID)})

    def _on_connected(self, _client: NewClient, _ev: Any) -> None:
        self.pair_code = None
        self.last_error = None
        self._set_status("connected")
        threading.Thread(target=self._after_connect, name="after-connect", daemon=True).start()

    def _after_connect(self) -> None:
        self.lids.normalize_store()
        self.saved_names.sync()

    def _on_logged_out(self, _client: NewClient, _ev: Any) -> None:
        self.last_error = "WhatsApp logged this device out. Run: wa login --phone <number>"
        self._set_status("logged_out")

    def _on_message(self, _client: NewClient, ev: Any) -> None:
        try:
            self.lids.normalize_message(ev)
            msg = ev.Message
            inner = content.unwrap(msg)
            chat = jids.to_str(jids.non_device(ev.Info.MessageSource.Chat)) or ""
            proto = inner.protocolMessage if inner.HasField("protocolMessage") else None
            if proto is not None and proto.key.ID:
                if proto.HasField("editedMessage"):
                    text = content.describe(proto.editedMessage)["text"]
                    self.store.apply_edit(chat, proto.key.ID, text)
                    self.publish({"event": "edited", "chat": chat, "id": proto.key.ID, "text": text})
                elif proto.type == proto.REVOKE:
                    self.store.mark_deleted(chat, proto.key.ID)
                    self.publish({"event": "deleted", "chat": chat, "id": proto.key.ID})
                return
            saved = self.store.save_message(ev)
            if not saved["from_me"] and saved["type"] not in ("reaction", "poll_vote"):
                self.store.bump_unread(chat)
            self.publish({"event": "message", "message": saved})
        except Exception:  # noqa: BLE001 - one bad message must not kill the daemon
            log.exception("could not store a message")

    def _on_history(self, _client: NewClient, ev: Any) -> None:
        try:
            counts = save_history(self.store, ev.Data, self.own_jid())
            counts["lid_ids_moved"] = self.lids.normalize_store()
            self.publish({"event": "history_sync", **counts})
        except Exception:  # noqa: BLE001
            log.exception("could not store history sync")

    def _on_receipt(self, _client: NewClient, ev: Any) -> None:
        self.publish({"event": "receipt", "chat": jids.to_str(ev.MessageSource.Chat),
                      "ids": list(ev.MessageIDs), "type": str(ev.Type)})

    # ---- lifecycle ----------------------------------------------------
    def info(self) -> dict[str, Any]:
        return {"status": self.status, "pid": os.getpid(), "me": self.own_jid(), "pair_code": self.pair_code,
                "last_error": self.last_error, "uptime_s": int(time.time() - self.started),
                "store": self.store.stats()}

    def run(self) -> None:
        """Blocks: connects and serves until stopped."""
        self.client.connect()

    def stop(self) -> None:
        try:
            self.client.disconnect()
        finally:
            self.client.stop()
