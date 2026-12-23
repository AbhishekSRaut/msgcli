"""Process entry point of the WhatsApp daemon: `python -m msgcli.whatsapp.daemon_main`."""
from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import sys

from msgcli.core.paths import service_dir
from msgcli.whatsapp.daemon import Daemon
from msgcli.whatsapp.rpc_server import RpcServer

STATE_FILE = "daemon.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pair-phone", help="Phone number to link with a pairing code (first login).")
    args = parser.parse_args()
    folder = service_dir("whatsapp")
    handler = logging.handlers.RotatingFileHandler(folder / "daemon.log", maxBytes=5_000_000, backupCount=3,
                                                   encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # neonize logs every frame at debug level; keep only warnings from it
    logging.getLogger("whatsmeow").setLevel(logging.WARNING)
    logging.getLogger("neonize").setLevel(logging.WARNING)

    from msgcli.core.paths import env

    daemon = Daemon(pair_phone=args.pair_phone or env("MSGCLI_PAIR_PHONE"))
    state_path = folder / STATE_FILE
    server = RpcServer(daemon, on_shutdown=daemon.stop)
    server.serve_in_background()
    state_path.write_text(json.dumps({"pid": os.getpid(), "port": server.port, "token": server.token}))
    logging.info("daemon started pid=%s port=%s", os.getpid(), server.port)
    try:
        daemon.run()
    finally:
        try:
            current = json.loads(state_path.read_text())
            if current.get("pid") == os.getpid():
                state_path.unlink()
        except (OSError, ValueError):
            pass
        logging.info("daemon stopped")
    sys.exit(0)


if __name__ == "__main__":
    main()
