"""Cutting a page into columns at the gaps between them."""
from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw

from msgcli.drive import columns, ocr

from .fake_drive import run

# Text columns of uneven width with a margin, as (left, right).
LAYOUT = [(100, 330), (350, 600), (620, 850)]


@pytest.fixture
def page() -> bytes:
    image = Image.new("RGB", (950, 400), "white")
    draw = ImageDraw.Draw(image)
    for left, right in LAYOUT:
        for y in range(40, 360, 12):
            for x in range(left, right - 4, 8):
                draw.rectangle((x, y, x + 4, y + 6), fill="black")
    out = io.BytesIO()
    image.save(out, "JPEG", quality=95)
    return out.getvalue()


def test_cuts_fall_in_the_gaps_and_lose_nothing(page) -> None:
    widths = [Image.open(io.BytesIO(part)).width for part in columns.split(page, 3)]
    assert sum(widths) == 950
    assert 326 <= widths[0] <= 350 and 596 <= widths[0] + widths[1] <= 620


def test_blank_page_does_not_crash() -> None:
    out = io.BytesIO()
    Image.new("RGB", (300, 300), "white").save(out, "JPEG")
    assert len(columns.split(out.getvalue(), 4)) == 4


def test_columns_are_read_left_to_right(monkeypatch, tmp_path, page) -> None:
    from msgcli.drive import connection

    seen = []
    monkeypatch.setattr(connection, "credentials", lambda: None)
    monkeypatch.setattr(ocr, "remove_leftovers", lambda: None)
    monkeypatch.setattr(ocr, "read_picture", lambda jpeg, _lang: seen.append(jpeg) or f"column {len(seen)}")
    (tmp_path / "p.jpg").write_bytes(page)
    text = run("ocr", str(tmp_path / "p.jpg"), "--columns", "3")["data"][0]["text"][0]["text"]
    assert text == "column 1\n\ncolumn 2\n\ncolumn 3"
