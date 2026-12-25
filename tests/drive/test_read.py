"""Finding, listing, reading and downloading, against a fake Drive (no network)."""
from __future__ import annotations

import pytest

from msgcli.core.errors import CliError
from msgcli.drive import connection, items
from .fake_drive import FakeDrive, Reply, item, run

FID = "A" * 20
DOC = "application/vnd.google-apps.document"
MISSING = CliError("drive_file_not_found", "x")


def fake(monkeypatch, *routes) -> FakeDrive:
    drive = FakeDrive(*routes)
    monkeypatch.setattr(connection, "request", drive)
    return drive


@pytest.mark.parametrize("ref", [
    FID, f"https://drive.google.com/file/d/{FID}/view?usp=sharing", f"https://drive.google.com/open?id={FID}",
    f"https://docs.google.com/document/d/{FID}/edit#heading=h.1", f"https://drive.google.com/drive/folders/{FID}"])
def test_ids_and_links_resolve_directly(monkeypatch, ref) -> None:
    fake(monkeypatch, ("GET", f"/files/{FID}", item()))
    assert items.resolve(ref)["id"] == FID


def test_name_that_looks_like_an_id_falls_back_to_name(monkeypatch) -> None:
    name = "monthly_report_2026_final"
    drive = fake(monkeypatch, ("GET", f"/files/{name}", MISSING), ("GET", "/files", {"files": [item(name=name)]}))
    assert items.resolve(name)["name"] == name
    assert f"name = '{name}'" in drive.calls[-1][2]["params"]["q"]


def test_same_name_twice_is_ambiguous(monkeypatch) -> None:
    fake(monkeypatch, ("GET", "/files", {"files": [item("B" * 20), item("C" * 20)]}))
    error = run("info", "a.txt")["error"]
    assert error["code"] == "ambiguous_file" and "B" * 20 in error["message"] and "C" * 20 in error["message"]


def test_quotes_in_names_are_escaped() -> None:
    assert items.quote("Ravi's \\ file") == "'Ravi\\'s \\\\ file'"


def test_list_builds_query_and_pages(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", "/files", {"files": [item()], "nextPageToken": "t"}))
    out = run("list", "--name", "inv", "--type", "pdf", "--since", "2026-12-01", "--limit", "2")
    assert out["ok"] and len(out["data"]) == 2 and len(drive.calls) == 2
    query = drive.calls[0][2]["params"]["q"]
    for part in ("trashed = false", "name contains 'inv'", "application/pdf", "2026-12-01T00:00:00+00:00"):
        assert part in query


def test_full_text_search_sends_no_order(monkeypatch) -> None:
    drive = fake(monkeypatch, ("GET", "/files", {"files": []}))
    assert run("list", "--text", "tax")["data"] == []
    assert "orderBy" not in drive.calls[0][2]["params"]


def test_download_plain_file_never_overwrites(monkeypatch, tmp_path) -> None:
    (tmp_path / "a.txt").write_text("old")
    drive = fake(monkeypatch, ("GET", f"/files/{FID}", item()))
    real = drive.__call__

    def answer(method, url, **kw):
        return Reply(content=b"new") if (kw.get("params") or {}).get("alt") == "media" else real(method, url, **kw)

    monkeypatch.setattr(connection, "request", answer)
    saved = run("download", FID, "--out", str(tmp_path))["data"][0]
    assert saved["path"].endswith("a_1.txt") and saved["size"] == 3
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.txt", "a_1.txt"]
    assert (tmp_path / "a.txt").read_text() == "old"


@pytest.mark.parametrize("args,ending", [([], ".docx"), (["--as", "pdf"], ".pdf")])
def test_google_doc_is_exported(monkeypatch, tmp_path, args, ending) -> None:
    fake(monkeypatch, ("GET", f"/files/{FID}/export", Reply(content=b"x")),
         ("GET", f"/files/{FID}", item(name="Notes", mime=DOC)))
    assert run("download", FID, "--out", str(tmp_path), *args)["data"][0]["path"].endswith("Notes" + ending)


def test_download_refuses_folder_and_pointless_conversion(monkeypatch, tmp_path) -> None:
    fake(monkeypatch, ("GET", f"/files/{FID}", item(mime=items.FOLDER)))
    assert run("download", FID, "--out", str(tmp_path))["error"]["code"] == "cannot_download"
    fake(monkeypatch, ("GET", f"/files/{FID}", item()))
    assert run("download", FID, "--as", "pdf", "--out", str(tmp_path))["error"]["code"] == "cannot_convert"


def test_text_of_doc_is_cut_and_binary_is_refused(monkeypatch) -> None:
    fake(monkeypatch, ("GET", f"/files/{FID}/export", Reply(content="\ufeffनमस्ते".encode())),
         ("GET", f"/files/{FID}", item(mime=DOC)))
    data = run("text", FID, "--max-chars", "3")["data"]
    assert data["text"] == "नमस्ते"[:3] and data["truncated"] and data["chars"] == 6
    fake(monkeypatch, ("GET", f"/files/{FID}", item(mime="image/png")))
    assert run("text", FID)["error"]["code"] == "no_text"
