"""Unit tests for msgcli.whatsapp.rpc_server."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from msgcli.core.errors import CliError
from msgcli.whatsapp.rpc_server import RpcServer
from msgcli.whatsapp.store import Store


def _make_server(tmp_path) -> RpcServer:
    daemon = SimpleNamespace(
        store=Store(tmp_path / "m.sqlite3"),
        status="connected",
        last_error=None,
        own_jid=lambda: "919999999999@s.whatsapp.net",
        info=lambda: {"status": "connected", "me": "919999999999@s.whatsapp.net"},
    )
    server = RpcServer(daemon, on_shutdown=lambda: None)
    return server


def test_call_dispatch_and_error_handling(tmp_path) -> None:
    server = _make_server(tmp_path)
    try:
        ok = server.call("status", {})
        assert ok == {"ok": True, "data": {"status": "connected", "me": "919999999999@s.whatsapp.net"}}

        unknown = server.call("does_not_exist", {})
        assert unknown["ok"] is False
        assert unknown["error"]["code"] == "unknown_method"

        bad_params = server.call("status", {"unexpected": 123})
        assert bad_params["ok"] is False
        assert bad_params["error"]["code"] == "bad_params"

        def _boom(_d):
            raise CliError("custom_code", "boom message")

        server.methods["boom"] = _boom
        err = server.call("boom", {})
        assert err == {"ok": False, "error": {"code": "custom_code", "message": "boom message"}}
    finally:
        server.httpd.server_close()


def test_http_token_auth_and_json_response(tmp_path) -> None:
    server = _make_server(tmp_path)
    server.serve_in_background()
    try:
        url = f"http://127.0.0.1:{server.port}/rpc"
        body = json.dumps({"method": "status", "params": {}}).encode("utf-8")

        bad_req = urllib.request.Request(
            url,
            data=body,
            headers={"X-Token": "wrong-token", "Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 403

        good_req = urllib.request.Request(
            url,
            data=body,
            headers={"X-Token": server.token, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(good_req, timeout=5) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["data"]["status"] == "connected"
    finally:
        server.httpd.shutdown()
        server.httpd.server_close()
