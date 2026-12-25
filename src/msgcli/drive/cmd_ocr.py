"""The ocr command: text out of scanned PDFs and pictures."""
from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterator

import click

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file, unique_path
from msgcli.core.output import json_command
from msgcli.drive import columns, connection, ocr
from msgcli.drive.pdf_text import PdfFile, parse_pages

PICTURES = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif")
AT_ONCE = 4  # pages sent to Google together
STOP_CODES = ("drive_not_logged_in", "drive_login_expired", "drive_no_permission")  # the next page would fail too


def register(cli: click.Group) -> None:
    cli.add_command(ocr_command)


@click.command("ocr", help="Read the text in local PDFs and pictures (scans, photos), in Hindi, Marathi, English and "
                           "more. A folder means every PDF and picture directly in it. Pages go to the owner's Google "
                           "Drive as temporary files and are deleted at once. "
                           "Example: drive ocr scan.pdf --pages 1-5 --out ./text")
@click.argument("paths", nargs=-1, required=True)
@click.option("--pages", help="PDF pages, for example 1-5,8,10- (default: all).")
@click.option("--mode", type=click.Choice(["auto", "ocr", "text"]), default="auto", show_default=True,
              help="auto: use a PDF's own text only where it is healthy English, else OCR. ocr: always OCR. "
                   "text: only the PDF's own text, sends nothing to Google.")
@click.option("--lang", help="Language hint such as hi, mr or en. Normally not needed.")
@click.option("--columns", "column_count", default=1, show_default=True, type=click.IntRange(1, 8),
              help="Newspaper or magazine columns across the picture (two facing pages of 2 columns = 4). Use it when "
                   "lines of neighbouring columns come out mixed.")
@click.option("--dpi", default=300, show_default=True, type=click.IntRange(72, 600), help="Sharpness of PDF pages.")
@click.option("--out", "out_dir", help="Save each result as a .txt file in this folder and leave the text out of the "
                                       "JSON (best for long documents).")
@json_command
def ocr_command(paths: tuple[str, ...], pages: str | None, mode: str, lang: str | None, column_count: int,
                dpi: int, out_dir: str | None) -> list[dict]:
    files = [f for p in paths for f in _files(p)]
    if mode == "text" and any(f.suffix.lower() != ".pdf" for f in files):
        raise CliError("no_text", "--mode text works with PDFs only.")
    if mode != "text":
        connection.credentials()  # one refresh here, not one in each thread
        ocr.remove_leftovers()
    results = []
    for file in files:
        try:
            results.append(_read_file(file, pages, mode, lang, column_count, dpi, out_dir))
        except CliError as exc:
            if len(files) == 1:
                raise
            results.append({"file": str(file), "error": {"code": exc.code, "message": exc.message}})
    return results


def _files(path: str) -> list[Path]:
    folder = Path(path).expanduser()
    if folder.is_dir():
        found = sorted(f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in (".pdf", *PICTURES))
        if not found:
            raise CliError("nothing_to_read", f"No PDFs or pictures in {path}")
        return found
    file = existing_file(path)
    if file.suffix.lower() not in (".pdf", *PICTURES):
        raise CliError("cannot_read", f"{file.name} is not a PDF or a picture.")
    return [file]


def _read_file(file: Path, pages: str | None, mode: str, lang: str | None, column_count: int, dpi: int,
               out_dir: str | None) -> dict:
    if file.suffix.lower() == ".pdf":
        read = _read_pdf(file, pages, mode, lang, column_count, dpi)
    else:
        read = _ocr_all(((n, picture) for n, picture in enumerate(_pictures(file), 1)), lang, column_count)
    result: dict[str, Any] = {"file": str(file), "pages": len(read),
                              "ocr_pages": sum(p["source"] == "ocr" for p in read)}
    failed = [p["page"] for p in read if p["source"] == "failed"]
    if failed:
        result["failed_pages"] = failed
    if not out_dir:
        return {**result, "text": read}
    target = unique_path(Path(out_dir).expanduser(), file.stem + ".txt")
    target.write_text("\n\n\f\n\n".join(p["text"] for p in read), encoding="utf-8")
    return {**result, "path": str(target), "chars": sum(len(p["text"]) for p in read)}


def _read_pdf(file: Path, pages: str | None, mode: str, lang: str | None, column_count: int,
              dpi: int) -> list[dict]:
    pdf = PdfFile(file)
    try:
        done, scan = [], []
        for index in parse_pages(pages, len(pdf)):
            text, reliable = ("", False) if mode == "ocr" else pdf.text_layer(index)
            if mode == "text" or reliable:
                done.append({"page": index + 1, "source": "pdf_text", "text": text})
            else:
                scan.append(index)
        done += _ocr_all(((i + 1, pdf.picture(i, dpi)) for i in scan), lang, column_count)
        return sorted(done, key=lambda p: p["page"])
    finally:
        pdf.close()


def _ocr_all(pictures: Iterator[tuple[int, bytes]], lang: str | None, column_count: int) -> list[dict]:
    """OCR a few pages at a time; pictures are made only when needed, so a long PDF does not fill the memory."""
    done: list[dict] = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        while batch := [p for _, p in zip(range(AT_ONCE), pictures)]:
            done += pool.map(lambda p: _ocr_page(*p, lang, column_count), batch)
    if done and all(p["source"] == "failed" for p in done):
        raise CliError("ocr_failed", f"No page could be read. {done[0]['text']}")
    return done


def _ocr_page(number: int, picture: bytes, lang: str | None, column_count: int) -> dict:
    """One page. A page that fails is marked, so the rest of a long book is not lost."""
    try:
        parts = columns.split(picture, column_count) if column_count > 1 else [picture]
        texts = [ocr.read_picture(part, lang) for part in parts]
        return {"page": number, "source": "ocr", "text": "\n\n".join(t for t in texts if t)}
    except CliError as exc:
        if exc.code in STOP_CODES:
            raise
        return {"page": number, "source": "failed", "text": f"[page {number} could not be read: {exc.message}]"}


def _pictures(file: Path) -> Iterator[bytes]:
    """Each picture in the file as JPEG, turned the way the camera was held (a TIFF can hold several pages)."""
    from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

    try:
        with Image.open(file) as image:
            many = image.format == "TIFF"
            for frame in ImageSequence.Iterator(image) if many else [image]:
                upright = ImageOps.exif_transpose(frame).convert("RGBA")
                page = Image.new("RGB", upright.size, "white")
                page.paste(upright, mask=upright.getchannel("A"))
                out = io.BytesIO()
                page.save(out, "JPEG", quality=92)
                yield out.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise CliError("cannot_read", f"{file.name} is not a readable picture.") from exc
