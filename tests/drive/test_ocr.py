"""OCR: choosing pages, distrusting broken text layers, and temporary files (no network)."""
from __future__ import annotations

import json

import pytest
from PIL import Image

from msgcli.core.errors import CliError
from msgcli.drive import cmd_ocr, connection, ocr, pdf_text

from .fake_drive import FakeDrive, Reply, run

ENGLISH = "The office will remain closed on Monday. All of the forms have to be sent to us by the end of this week. "


@pytest.mark.parametrize("spec,pages", [
    (None, [0, 1, 2, 3, 4]), ("2", [1]), ("1-2,4", [0, 1, 3]), ("4-", [3, 4]), ("-2", [0, 1]), ("3-99", [2, 3, 4]),
    ("2,1-2", [0, 1])])
def test_page_ranges(spec, pages) -> None:
    assert pdf_text.parse_pages(spec, 5) == pages


@pytest.mark.parametrize("spec", ["x", "1-2-3", "9", "-", "0"])
def test_bad_page_ranges(spec) -> None:
    with pytest.raises(CliError) as caught:
        pdf_text.parse_pages(spec, 5)
    assert caught.value.code == "bad_pages"


@pytest.mark.parametrize("text,fonts,reliable", [
    (ENGLISH, {"Arial"}, True),
    (ENGLISH + "Café résumé naïve façade – “quoted” €50", {"Arial"}, True),
    ("Scanned by CamScanner", {"Times-Roman"}, False),
    (ENGLISH + "महाराष्ट्र", {"Mangal"}, False),
    (ENGLISH + "ŮȑǛȨŠǠ", {"X"}, False),
    (ENGLISH + "\ue001\ue002\ue003", {"X"}, False),
    ("ijarq gekjh vkf[+kjh izSfDVl ds ckn rks igyokuksa dks eSMe gwp ds vkWfQl esa rkys esa j[kk x;k Fkk vkSj rc muds lkFk", {"AjayNormal"}, False),
    (ENGLISH, {"ABCDEF+KrutiDev010"}, False)])
def test_only_healthy_text_layers_are_trusted(text, fonts, reliable) -> None:
    assert pdf_text.layer_is_reliable(text, fonts) is reliable


@pytest.fixture
def pdf(monkeypatch, tmp_path):
    """A PDF whose page 1 has good text and whose pages 2 to 6 do not."""
    class Fake:
        def __init__(self, _path):
            pass

        def __len__(self):
            return 6

        def text_layer(self, index):
            return ("good text" if index == 0 else "junk"), index == 0

        def picture(self, index, _dpi):
            return str(index + 1).encode()

        def close(self):
            pass

    monkeypatch.setattr(cmd_ocr, "PdfFile", Fake)
    monkeypatch.setattr(connection, "credentials", lambda: None)
    monkeypatch.setattr(ocr, "remove_leftovers", lambda: None)
    monkeypatch.setattr(ocr, "read_picture", lambda jpeg, _lang: "ocr " + jpeg.decode())
    path = tmp_path / "a.pdf"
    path.write_bytes(b"x")
    return str(path)


def test_auto_mixes_text_layer_and_ocr_in_page_order(pdf) -> None:
    data = run("ocr", pdf)["data"][0]
    assert [p["text"] for p in data["text"]] == ["good text"] + [f"ocr {n}" for n in range(2, 7)]
    assert data["ocr_pages"] == 5


def test_forced_modes(pdf) -> None:
    assert run("ocr", pdf, "--mode", "ocr", "--pages", "1")["data"][0]["text"][0]["text"] == "ocr 1"
    assert run("ocr", pdf, "--mode", "text", "--pages", "2")["data"][0]["text"][0]["text"] == "junk"


def test_out_writes_a_file_and_never_overwrites(pdf, tmp_path) -> None:
    first = run("ocr", pdf, "--out", str(tmp_path / "o"))["data"][0]
    second = run("ocr", pdf, "--out", str(tmp_path / "o"))["data"][0]
    assert "text" not in first and first["path"] != second["path"]
    assert "ocr 6" in (tmp_path / "o" / "a.txt").read_text(encoding="utf-8")


def test_folder_reports_a_bad_file_and_reads_the_rest(monkeypatch, pdf, tmp_path) -> None:
    (tmp_path / "bad.png").write_bytes(b"not a picture")
    Image.new("RGBA", (5, 5)).save(tmp_path / "ok.webp")
    (tmp_path / "notes.txt").write_text("x")
    monkeypatch.setattr(ocr, "read_picture", lambda jpeg, _lang: "read")
    data = run("ocr", str(tmp_path))["data"]
    assert [bool(d.get("error")) for d in data] == [False, True, False]


def test_one_failed_page_does_not_lose_the_others(monkeypatch, pdf) -> None:
    def read(jpeg, _lang):
        if jpeg == b"3":
            raise CliError("drive_error", "odd page")
        return "ok"

    monkeypatch.setattr(ocr, "read_picture", read)
    data = run("ocr", pdf)["data"][0]
    assert data["failed_pages"] == [3] and data["ocr_pages"] == 4 and len(data["text"]) == 6


@pytest.mark.parametrize("code,shown", [("drive_error", "ocr_failed"), ("drive_login_expired", "drive_login_expired")])
def test_total_failure_is_an_error(monkeypatch, pdf, code, shown) -> None:
    def read(*_):
        raise CliError(code, "x")

    monkeypatch.setattr(ocr, "read_picture", read)
    assert run("ocr", pdf)["error"]["code"] == shown


def test_unsuitable_input(tmp_path) -> None:
    (tmp_path / "a.docx").write_bytes(b"x")
    assert run("ocr", str(tmp_path / "a.docx"))["error"]["code"] == "cannot_read"
    assert run("ocr", str(tmp_path / "none.pdf"))["error"]["code"] == "file_not_found"


def test_temporary_doc_is_deleted_even_when_reading_fails(monkeypatch) -> None:
    drive = FakeDrive(("POST", "/files", {"id": "tmp1"}), ("DELETE", "/files/tmp1", {}),
                      ("GET", "/export", CliError("drive_error", "x")))
    monkeypatch.setattr(connection, "request", drive)
    with pytest.raises(CliError):
        ocr.read_picture(b"jpeg")
    assert len(drive.sent("DELETE")) == 1


def test_picture_text_is_cleaned_and_hint_is_optional(monkeypatch) -> None:
    drive = FakeDrive(("POST", "/files", {"id": "tmp1"}), ("DELETE", "/files/tmp1", {}),
                      ("GET", "/export", Reply(content="\ufeff________________\r\n\r\nनमस्ते\r\n____\r\n".encode())))
    monkeypatch.setattr(connection, "request", drive)
    assert ocr.read_picture(b"jpeg") == "नमस्ते\n____"
    call = drive.sent("POST")[0][1]
    assert "ocrLanguage" not in call["params"] and b"jpeg" in call["data"]
    ocr.read_picture(b"jpeg", "mr")
    assert drive.sent("POST")[1][1]["params"]["ocrLanguage"] == "mr"


def test_leftovers_are_found_only_by_our_private_mark(monkeypatch) -> None:
    drive = FakeDrive(("GET", "/files", {"files": [{"id": "old"}]}), ("DELETE", "/files/old", {}))
    monkeypatch.setattr(connection, "request", drive)
    ocr.remove_leftovers()
    query = drive.sent("GET")[0][1]["params"]["q"]
    assert "appProperties has" in query and "createdTime <" in query and json.dumps("name") not in query
    assert len(drive.sent("DELETE")) == 1
