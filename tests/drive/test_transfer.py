"""Piecewise upload against a small pretend upload server that can drop connections."""
from __future__ import annotations

import re

import pytest

from msgcli.core.errors import CliError
from msgcli.drive import connection, transfer

from .fake_drive import Reply, item

CONTENT = bytes(range(25))


class Server:
    """Keeps the bytes it gets. faults maps a PUT number to how many bytes arrive before the line drops."""

    def __init__(self, faults: dict[int, int] | None = None):
        self.got, self.faults, self.puts, self.starts = b"", faults or {}, 0, 0
        self.gone = False

    def __call__(self, method, url, data=b"", headers=None, **_):
        if method == "POST":
            self.starts, self.got, self.gone = self.starts + 1, b"", False
            return Reply(headers={"Location": "https://up/1"})
        if self.gone:
            raise CliError("drive_file_not_found", "gone")
        self.puts += 1
        start, end, total = re.fullmatch(r"bytes (?:(\d+)-(\d+)|\*)/(\d+)", headers["Content-Range"]).groups()
        if start is not None:
            assert int(start) == len(self.got) and int(end) - int(start) + 1 == len(data)
            keep = self.faults.get(self.puts)
            self.got += data if keep is None else data[:keep]
            if keep is not None:
                raise CliError("network_error", "dropped")
        if len(self.got) == int(total):
            return Reply(item())
        return Reply(headers={"Range": f"bytes=0-{len(self.got) - 1}"} if self.got else {}, status_code=308)


@pytest.fixture
def big(monkeypatch, tmp_path):
    monkeypatch.setenv("MSGCLI_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(transfer, "PIECE", 10)
    monkeypatch.setattr(transfer.time, "sleep", lambda _: None)
    path = tmp_path / "big.db"
    path.write_bytes(CONTENT)
    return path


def saved_uploads(tmp_path) -> list:
    return list((tmp_path / "home" / "drive" / "uploads").glob("*"))


@pytest.mark.parametrize("faults", [{}, {1: 0}, {2: 4}, {3: 5}, {1: 3, 3: 0, 5: 2}])
def test_every_byte_arrives_once_despite_drops(monkeypatch, tmp_path, big, faults) -> None:
    server = Server(faults)
    monkeypatch.setattr(connection, "request", server)
    assert transfer.send_file(big, {"name": "big.db"})["id"]
    assert server.got == CONTENT and server.starts == 1 and not saved_uploads(tmp_path)


def test_second_run_continues_the_first(monkeypatch, tmp_path, big) -> None:
    server = Server({2: 3})
    monkeypatch.setattr(connection, "request", server)
    monkeypatch.setattr(transfer, "MAX_FAILURES", 0)
    with pytest.raises(CliError):
        transfer.send_file(big, {"name": "big.db"})
    assert len(server.got) == 13 and len(saved_uploads(tmp_path)) == 1
    transfer.send_file(big, {"name": "big.db"})
    assert server.got == CONTENT and server.starts == 1 and not saved_uploads(tmp_path)


def test_starts_again_when_google_dropped_the_upload(monkeypatch, big) -> None:
    server = Server({2: 3})
    monkeypatch.setattr(connection, "request", server)
    monkeypatch.setattr(transfer, "MAX_FAILURES", 0)
    with pytest.raises(CliError):
        transfer.send_file(big, {"name": "big.db"})
    server.gone = True
    transfer.send_file(big, {"name": "big.db"})
    assert server.got == CONTENT and server.starts == 2


def test_a_refusal_is_not_retried(monkeypatch, big) -> None:
    calls = []

    def refuse(method, *_, **__):
        if method == "POST":
            return Reply(headers={"Location": "https://up/1"})
        calls.append(1)
        raise CliError("drive_no_permission", "full")

    monkeypatch.setattr(connection, "request", refuse)
    with pytest.raises(CliError):
        transfer.send_file(big, {})
    assert len(calls) == 1


def test_a_file_that_changes_meanwhile_is_reported(monkeypatch, big) -> None:
    server = Server()

    def request(method, *args, **kwargs):
        if method == "PUT" and server.puts == 1:
            with big.open("ab") as handle:
                handle.write(b"more")
        return server(method, *args, **kwargs)

    monkeypatch.setattr(connection, "request", request)
    with pytest.raises(CliError) as caught:
        transfer.send_file(big, {})
    assert caught.value.code == "file_changed"
