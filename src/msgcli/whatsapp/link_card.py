"""Text with a link card (title + description), built the way WinZapp sends it.

neonize's own `link_preview=True` puts the page's full-size image inline as the "thumbnail"; WhatsApp's server
refuses that message with error 479 (to people and groups alike). WinZapp never uses it: it sends only title,
description and matchedText. So do we. If the page cannot be read, the text goes without a card.
"""
from __future__ import annotations

import logging

from neonize.client import _HTTP_LINK_RE, link_preview, validate_link
from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import ExtendedTextMessage, Message

log = logging.getLogger(__name__)
MAX_TITLE = 200
MAX_DESCRIPTION = 500


def first_link(text: str) -> str | None:
    return next((link for link in _HTTP_LINK_RE.findall(text or "") if validate_link(link)), None)


def card_fields(url: str) -> dict[str, str] | None:
    """{"title", "description", "matchedText"} for the page, or None when it cannot be read."""
    try:
        page = link_preview(url)
    except Exception:  # noqa: BLE001 - a page that cannot be read only loses its card
        log.warning("no link card: the page could not be read")
        return None
    title = str(page.title or "").strip()[:MAX_TITLE]
    description = str(page.description or "").strip()[:MAX_DESCRIPTION]
    if not title and not description:
        return None
    return {"title": title, "description": description, "matchedText": url}


def text_with_card(text: str) -> Message | None:
    """The message with a link card, or None (send the plain text instead)."""
    url = first_link(text)
    fields = card_fields(url) if url else None
    if not fields:
        return None
    return Message(extendedTextMessage=ExtendedTextMessage(text=text, **fields))
