"""Uploading, organising and sharing, against a fake Drive (no network)."""
from __future__ import annotations

import pytest

from msgcli.drive import connection, items
from .fake_drive import FakeDrive, Reply, item, run

FID, DIR = "A" * 20, "D" * 20
OWNER = {"id": "1", "type": "user", "role": "owner", "emailAddress": "me@example.com"}
RAVI = {"id": "2", "type": "user", "role": "reader", "emailAddress": "ravi@example.com"}


def fake(monkeypatch, *routes) -> FakeDrive:
    drive = FakeDrive(*routes)
    monkeypatch.setattr(connection, "request", drive)
    return drive


@pytest.mark.parametrize("content", [b"hello", b""])
def test_upload_streams_the_file(monkeypatch, tmp_path, content) -> None:
    (tmp_path / "r.pdf").write_bytes(content)
    drive = fake(monkeypatch, ("GET", f"/files/{DIR}", item(DIR, "Reports", items.FOLDER)),
                 ("POST", "/files", Reply(headers={"Location": "https://up/1"})), ("PUT", "/1", item(name="r.pdf")))
    assert run("upload", str(tmp_path / "r.pdf"), "--folder", DIR)["data"][0]["name"] == "r.pdf"
    start = drive.sent("POST")[0][1]
    assert start["json"] == {"name": "r.pdf", "parents": [DIR]}
    assert start["headers"]["X-Upload-Content-Length"] == str(len(content))
    assert drive.sent("PUT")[0][1]["data"] == content


def test_upload_convert_makes_a_google_file(monkeypatch, tmp_path) -> None:
    (tmp_path / "n.docx").write_bytes(b"x")
    drive = fake(monkeypatch, ("POST", "/files", Reply(headers={"Location": "https://up/1"})), ("PUT", "/1", item()))
    assert run("upload", str(tmp_path / "n.docx"), "--convert")["ok"]
    assert drive.sent("POST")[0][1]["json"] == {"name": "n", "mimeType": "application/vnd.google-apps.document"}


def test_upload_problems_are_found_before_any_call(monkeypatch, tmp_path) -> None:
    good = tmp_path / "a.zip"
    good.write_bytes(b"x")
    fake(monkeypatch)
    assert run("upload", str(good), str(tmp_path / "no.txt"))["error"]["code"] == "file_not_found"
    assert run("upload", str(good), str(good), "--name", "x")["error"]["code"] == "bad_name"
    assert run("upload", str(good), "--convert")["error"]["code"] == "cannot_convert"


def test_replace_keeps_the_id(monkeypatch, tmp_path) -> None:
    (tmp_path / "a.txt").write_bytes(b"v2")
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item()),
                 ("PATCH", f"/files/{FID}", Reply(headers={"Location": "https://up/1"})), ("PUT", "/1", item()))
    assert run("replace", FID, str(tmp_path / "a.txt"))["data"]["id"] == FID
    assert drive.sent("PATCH")[0][1]["json"] == {}


def test_move_swaps_parents(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item(parents=["old"])),
                 ("GET", f"/files/{DIR}", item(DIR, mime=items.FOLDER)), ("PATCH", f"/files/{FID}", item()))
    assert run("move", FID, "--to", DIR)["ok"]
    params = drive.sent("PATCH")[0][1]["params"]
    assert params["addParents"] == DIR and params["removeParents"] == "old"


def test_move_into_a_file_is_refused(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item()))
    assert run("move", FID, "--to", FID)["error"]["code"] == "not_a_folder"
    assert not drive.sent("PATCH")


def test_delete_only_trashes_and_checks_every_name_first(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item()), ("GET", "/files", {"files": []}),
                 ("PATCH", f"/files/{FID}", item(trashed=True)))
    assert run("delete", FID, "missing.txt")["error"]["code"] == "drive_file_not_found"
    assert not drive.sent("PATCH")
    assert run("delete", FID)["data"][0]["trashed"] is True
    assert drive.sent("PATCH")[0][1]["json"] == {"trashed": True} and not drive.sent("DELETE")


def test_restore_looks_for_the_name_in_the_trash(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", "/files", {"files": [item()]}), ("PATCH", f"/files/{FID}", item()))
    assert run("restore", "a.txt")["ok"]
    assert "trashed = true" in drive.sent("GET")[0][1]["params"]["q"]


def test_share_needs_exactly_one_kind_of_target(monkeypatch) -> None:
    fake(monkeypatch)
    for args in ([], ["--with", "a@example.com", "--anyone"]):
        assert run("share", FID, *args)["error"]["code"] == "bad_share_target"
        assert run("unshare", FID, *args)["error"]["code"] == "bad_share_target"


def test_share_sends_no_email_unless_asked(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item()), ("POST", "/permissions", {}),
                 ("GET", "/permissions", {"permissions": [OWNER, RAVI]}))
    assert run("share", FID, "--with", "ravi@example.com")["data"]["access"][1]["role"] == "reader"
    call = drive.sent("POST")[0][1]
    assert call["params"]["sendNotificationEmail"] == "false"
    assert call["json"] == {"type": "user", "emailAddress": "ravi@example.com", "role": "reader"}


def test_unshare_removes_only_that_person(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item()), ("DELETE", "/permissions/2", {}),
                 ("GET", "/permissions", {"permissions": [OWNER, RAVI]}))
    assert run("unshare", FID, "--with", "RAVI@example.com")["ok"]
    assert [url for url, _ in drive.sent("DELETE")] == [f"/files/{FID}/permissions/2"]
    assert run("unshare", FID, "--with", "me@example.com")["error"]["code"] == "bad_share_target"
    assert run("unshare", FID, "--anyone")["error"]["code"] == "not_shared"
