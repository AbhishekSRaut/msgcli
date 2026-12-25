"""Cut a page picture into its columns, because Google can mix up the lines of columns that sit close together."""
from __future__ import annotations

import io

from PIL import Image, ImageFilter

_SEARCH = 0.2  # look for the gap this far (in column widths) to either side of an even split


def _ink(image: Image.Image) -> tuple[list[float], tuple[int, int]]:
    """Edge strength of every pixel column (letters have edges, gaps and plain paper have none), and the used width."""
    edges = image.convert("L").filter(ImageFilter.FIND_EDGES).crop((2, 2, image.width - 2, image.height - 2))
    line = edges.resize((edges.width, 1), Image.Resampling.BOX).convert("F")
    ink = [line.getpixel((x, 0)) for x in range(line.width)]
    limit = max(ink) * 0.08
    used = [x for x, value in enumerate(ink) if value > limit]
    return ink, (used[0], used[-1]) if used else (0, len(ink) - 1)


def cut_points(ink: list[float], used: tuple[int, int], count: int) -> list[int]:
    """The emptiest place near each even split."""
    left, right = used
    width = (right - left) / count
    half_gap = max(1, int(width * 0.015))
    cuts = []
    for number in range(1, count):
        middle, reach = left + width * number, width * _SEARCH
        places = range(max(half_gap, int(middle - reach)), min(len(ink) - half_gap, int(middle + reach)) + 1)
        cuts.append(min(places, key=lambda x: (sum(ink[x - half_gap:x + half_gap + 1]), abs(x - middle))))
    return cuts


def split(jpeg: bytes, count: int) -> list[bytes]:
    image = Image.open(io.BytesIO(jpeg)).convert("RGB")
    ink, used = _ink(image)
    borders = [0, *(c + 2 for c in cut_points(ink, used, count)), image.width]
    parts = []
    for left, right in zip(borders, borders[1:]):
        out = io.BytesIO()
        image.crop((left, 0, right, image.height)).save(out, "JPEG", quality=92)
        parts.append(out.getvalue())
    return parts
