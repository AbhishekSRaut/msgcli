"""Hidden WhatsApp ids (@lid) -> phone-number ids (@s.whatsapp.net).

Newer WhatsApp addresses many people by a linked-device id that is not their number. Left as is,
one person's chat splits in two and `wa messages <number>` misses messages. Every jid is turned
into the phone form when whatsmeow knows the mapping, and stored rows are moved to it.
"""
from __future__ import annotations

import logging
import threading
from typing import Any

from neonize.proto.Neonize_pb2 import JID

from msgcli.whatsapp import jids
from msgcli.whatsapp.store import Store

log = logging.getLogger("msgcli.wa.lid")


class LidResolver:
    def __init__(self, client: Any, store: Store):
        self.client = client
        self.store = store
        self._cache: dict[str, str] = {}
        self._lock = threading.Lock()

    def to_pn(self, jid: JID) -> JID:
        """The phone-number JID for a @lid JID when known, else the JID unchanged."""
        if jid.Server != "lid":
            return jid
        key = jids.to_str(jids.non_device(jid)) or ""
        with self._lock:
            pn = self._cache.get(key)
        if pn is None:
            pn = self._lookup(jid)  # unknown mappings are not cached: whatsmeow may learn them later
            if pn:
                with self._lock:
                    self._cache[key] = pn
                self.store.rename_jid(key, pn)
        return jids.parse(pn) if pn else jid  # type: ignore[return-value]

    def _lookup(self, jid: JID) -> str | None:
        try:
            found = self.client.get_pn_from_lid(jids.non_device(jid))
        except Exception:  # noqa: BLE001 - unknown mapping is normal
            return None
        text = jids.to_str(found) if found is not None else None
        return text if text and text.endswith("@" + jids.USER_SERVER) else None

    def normalize_message(self, ev: Any) -> None:
        src = ev.Info.MessageSource
        src.Chat.CopyFrom(self.to_pn(src.Chat))
        src.Sender.CopyFrom(self.to_pn(src.Sender))

    def normalize_store(self) -> int:
        """Move every stored @lid row whose phone number is now known. Returns how many ids moved."""
        moved = 0
        for lid_text in self.store.lid_jids():
            parsed = jids.parse(lid_text)
            if parsed is not None and self.to_pn(parsed).Server != "lid":
                moved += 1
        log.info("lid normalize: %s ids moved", moved)
        return moved
