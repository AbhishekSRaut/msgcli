"""Copy the names saved in the owner's phone book into the message store.

WhatsApp sends the phone book to a linked device as "app state"; whatsmeow keeps it in its own session database
(table whatsmeow_contacts, column full_name). Without this, `wa` only knows the name each person set on their own
profile (the "~name" push name), not the name the owner saved them under.
"""
from __future__ import annotations

import logging
import sqlite3
import threading
from pathlib import Path

from msgcli.whatsapp import jids
from msgcli.whatsapp.lid import LidResolver
from msgcli.whatsapp.store import Store

log = logging.getLogger(__name__)
DELAY_SECONDS = 20  # app-state changes come in bursts: copy once after the burst


class SavedNames:
    def __init__(self, store: Store, session_file: Path, lids: LidResolver):
        self.store = store
        self.session_file = session_file
        self.lids = lids
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def read(self) -> list[tuple[str, str]]:
        """(jid, saved name) pairs from whatsmeow's table, read-only."""
        if not self.session_file.exists():
            return []
        uri = f"file:{self.session_file.as_posix()}?mode=ro"
        with sqlite3.connect(uri, uri=True, timeout=10) as db:
            rows = db.execute("SELECT their_jid, COALESCE(NULLIF(full_name,''), NULLIF(first_name,'')) "
                              "FROM whatsmeow_contacts WHERE COALESCE(NULLIF(full_name,''), NULLIF(first_name,'')) IS NOT NULL").fetchall()
        return [(jid, name.strip()) for jid, name in rows if jid and name and name.strip()]

    def sync(self) -> int:
        """Copy every saved name into the store. Returns how many contacts got one."""
        try:
            count = 0
            for jid_text, name in self.read():
                parsed = jids.parse(jid_text)
                if parsed is None:
                    continue
                self.store.save_contact(jids.to_str(self.lids.to_pn(parsed)) or jid_text, name=name)
                count += 1
            log.warning("copied %d saved contact names", count)
            return count
        except Exception:  # noqa: BLE001 - names are a nicety; never break the daemon
            log.exception("could not copy saved contact names")
            return 0

    def soon(self) -> None:
        """Run sync() once, DELAY_SECONDS after the latest call (debounced)."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(DELAY_SECONDS, self.sync)
            self._timer.daemon = True
            self._timer.start()
