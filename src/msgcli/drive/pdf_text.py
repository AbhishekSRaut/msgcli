"""PDF pages: which ones to read, their hidden text layer, and a picture of the page for OCR.

Many Hindi and Marathi PDFs show correct text but carry a broken text layer, either scrambled or typed with an old
font such as Kruti Dev that stores Latin letters. So a text layer is used only when it reads like English; every
other page goes to OCR, which is slower but right. The limits below were measured on 547 e-books.
"""
from __future__ import annotations

import ctypes
import io
import re
from pathlib import Path
from typing import Any

from msgcli.core.errors import CliError

MIN_TEXT = 100  # less text means a scan, maybe with a stamp such as "Scanned by CamScanner"
MIN_COMMON = 8  # percent of words that are everyday English: broken pages had 0 to 5.1, English prose 11.6 or more
_COMMON = frozenset(
    "the of and to in a is that it for was on are as with his he be at by i this had not but from have you which or her "
    "she were they an we their been has will one all would there what if can when no said so who more".split())
_INDIC = re.compile("[\u0900-\u0dff]")
# Letters that real documents hardly use, but that a broken text layer is full of; also private-use and "unknown" signs.
_ODD = re.compile("[\u0000-\u0008\u000e-\u001f\u0180-\u036f\ue000-\uf8ff\ufffd]")
_OLD_FONT = re.compile(r"kruti|dev ?lys|shree-?(dev|lipi)|shivaji|chanakya|walkman|akruti|s[h]?usha|aps-?(c-?)?dv|dvb?w?-?tt",
                       re.IGNORECASE)


def parse_pages(spec: str | None, total: int) -> list[int]:
    """'1-3,8,10-' -> zero-based page numbers inside the document; nothing given means every page."""
    if not spec:
        return list(range(total))
    chosen: set[int] = set()
    for part in spec.replace(" ", "").split(","):
        match = re.fullmatch(r"(\d*)(-?)(\d*)", part)
        if not match or not (match[1] or match[3]):
            raise CliError("bad_pages", f"Not a page range: {part!r}. Example: 1-5,8,10-")
        first = int(match[1] or 1)
        last = int(match[3] or total) if match[2] else first
        chosen.update(range(first - 1, min(last, total)))
    pages = sorted(p for p in chosen if p >= 0)
    if not pages:
        raise CliError("bad_pages", f"No such pages: the PDF has {total}.")
    return pages


def layer_is_reliable(text: str, fonts: set[str]) -> bool:
    if len(text) < MIN_TEXT or _INDIC.search(text) or any(_OLD_FONT.search(f) for f in fonts):
        return False
    if len(_ODD.findall(text)) * 100 > len(text):
        return False
    words = [w.strip(".,;:!?\"'()“”‘’") for w in text.lower().split()]
    return sum(w in _COMMON for w in words) * 100 >= MIN_COMMON * len(words)


def _fonts(textpage: Any) -> set[str]:
    """Names of the fonts on the page (one character in twenty is checked)."""
    import pypdfium2.raw as raw

    names, name, flags = set(), ctypes.create_string_buffer(256), ctypes.c_int()
    for index in range(0, textpage.count_chars(), 20):
        if raw.FPDFText_GetFontInfo(textpage, index, name, len(name), ctypes.byref(flags)):
            names.add(name.value.decode("utf-8", errors="replace"))
    return names


class PdfFile:
    def __init__(self, path: Path):
        import pypdfium2

        try:
            self._pdf = pypdfium2.PdfDocument(str(path))
        except pypdfium2.PdfiumError as exc:
            raise CliError("bad_pdf", f"Cannot open {path.name}: damaged, or protected by a password.") from exc

    def __len__(self) -> int:
        return len(self._pdf)

    def text_layer(self, index: int) -> tuple[str, bool]:
        """(text, whether it can be trusted)"""
        textpage = self._pdf[index].get_textpage()
        text = textpage.get_text_bounded().replace("\r\n", "\n").strip()
        return text, layer_is_reliable(text, _fonts(textpage))

    def picture(self, index: int, dpi: int) -> bytes:
        image = self._pdf[index].render(scale=dpi / 72).to_pil().convert("RGB")
        out = io.BytesIO()
        image.save(out, "JPEG", quality=92)
        return out.getvalue()

    def close(self) -> None:
        self._pdf.close()
