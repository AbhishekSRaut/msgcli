"""Localhost-only HTTP endpoint the `wa` commands use to talk to the daemon.

POST /rpc  {"method": "...", "params": {...}}  with header X-Token (from daemon.json).
Answers {"ok": true, "data": ...} or {"ok": false, "error": {"code", "message"}}.
"""
from __future__ import annotations

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

from msgcli.core.errors import CliError
from msgcli.core.output import to_json
from msgcli.whatsapp import methods_chats, methods_groups, methods_media, methods_send, methods_story
from msgcli.whatsapp.daemon import Daemon

Method = Callable[..., Any]


def all_methods() -> dict[str, Method]:
    methods: dict[str, Method] = {}
    for module in (methods_chats, methods_send, methods_media, methods_groups, methods_story):
        methods.update(module.METHODS)
    return methods


class RpcServer:
    def __init__(self, daemon: Daemon, on_shutdown: Callable[[], None]):
        self.daemon = daemon
        self.token = secrets.token_hex(16)
        self.methods = all_methods()
        self.methods["shutdown"] = lambda d: (threading.Timer(0.3, on_shutdown).start(), {"stopping": True})[1]
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]

    def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        func = self.methods.get(method)
        if func is None:
            return {"ok": False, "error": {"code": "unknown_method", "message": method}}
        try:
            return {"ok": True, "data": func(self.daemon, **params)}
        except CliError as exc:
            return {"ok": False, "error": {"code": exc.code, "message": exc.message}}
        except TypeError as exc:
            return {"ok": False, "error": {"code": "bad_params", "message": str(exc)}}
        except Exception as exc:  # noqa: BLE001 - surfaced to the agent as JSON
            return {"ok": False, "error": {"code": type(exc).__name__, "message": str(exc) or repr(exc)}}

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 - http.server API
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)  # read first: rejecting unread data resets the socket
                if self.path != "/rpc" or not secrets.compare_digest(self.headers.get("X-Token", ""), server.token):
                    self.send_error(403)
                    return
                try:
                    request = json.loads(raw or b"{}")
                    answer = server.call(str(request.get("method")), dict(request.get("params") or {}))
                except json.JSONDecodeError:
                    answer = {"ok": False, "error": {"code": "bad_request", "message": "invalid JSON"}}
                body = to_json(answer).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args: Any) -> None:
                pass

        return Handler

    def serve_in_background(self) -> None:
        threading.Thread(target=self.httpd.serve_forever, name="wa-rpc", daemon=True).start()
