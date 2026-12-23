"""SSH forwarding: argument rewriting, download path mapping, temp cleanup (ssh is faked)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from msgcli.core import remote


class FakeSsh:
    def __init__(self):
        self.commands: list[str] = []

    def __call__(self, command, **kwargs):
        self.commands.append(command)
        if command.startswith("cat /") and "stdout" in kwargs:
            kwargs["stdout"].write(b"filedata")
        return subprocess.CompletedProcess(command, 0)


def _forwarder(monkeypatch, args, prog="wa"):
    fwd = remote.Forwarder("host", prog, args)
    fake = FakeSsh()
    monkeypatch.setattr(fwd, "_ssh", fake)
    return fwd, fake


def test_upload_rewrites_file_options(monkeypatch, tmp_path: Path) -> None:
    photo = tmp_path / "a b.jpg"
    photo.write_bytes(b"x")
    fwd, fake = _forwarder(monkeypatch, ["send", "me", "hi", "--file", str(photo), f"--photo={photo}"])
    fwd._upload_files()
    assert fwd.args[4] == str(fwd.tmp / "up" / "3" / "a b.jpg")
    assert fwd.args[5].startswith("--photo=" + str(fwd.tmp / "up"))
    assert any(c.startswith("cat > ") for c in fake.commands)
    assert fwd.uses_tmp


def test_missing_local_file_is_left_for_server_error(monkeypatch) -> None:
    fwd, fake = _forwarder(monkeypatch, ["send", "me", "--file", "nope.jpg"])
    fwd._upload_files()
    assert fwd.args[3] == "nope.jpg" and not fwd.uses_tmp and fake.commands == []


def test_download_out_is_redirected_and_fetched(monkeypatch, tmp_path: Path) -> None:
    fwd, _ = _forwarder(monkeypatch, ["download", "me", "ID1", "--out", str(tmp_path)])
    fwd._prepare_download()
    assert fwd.args[-2:] == ["--out", str(fwd.tmp / "dl")]
    assert fwd.args.count("--out") == 1
    server_path = str(fwd.tmp / "dl" / "sub" / "x.jpg")
    result = fwd._fetch({"ok": True, "data": [{"id": "ID1", "path": server_path}]})
    local = Path(result["data"][0]["path"])
    assert local == tmp_path / "sub" / "x.jpg"
    assert local.read_bytes() == b"filedata"


def test_non_download_commands_untouched(monkeypatch) -> None:
    fwd, fake = _forwarder(monkeypatch, ["messages", "me", "--limit", "5"])
    fwd._prepare_download()
    assert fwd.args == ["messages", "me", "--limit", "5"] and fwd.local_out is None and fake.commands == []


def test_listen_download_only_with_flag(monkeypatch) -> None:
    fwd, _ = _forwarder(monkeypatch, ["listen", "--timeout", "5"])
    fwd._prepare_download()
    assert fwd.local_out is None
    fwd2, _ = _forwarder(monkeypatch, ["listen", "--download"])
    fwd2._prepare_download()
    assert fwd2.local_out is not None


def test_no_remote_means_no_forward(monkeypatch) -> None:
    monkeypatch.delenv("MSGCLI_REMOTE", raising=False)
    remote.forward_if_remote("wa")  # returns normally instead of exiting
