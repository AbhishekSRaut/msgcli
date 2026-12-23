"""Link cards carry title/description/link only, never a thumbnail (the server refuses that with 479)."""
from __future__ import annotations

from types import SimpleNamespace

from msgcli.whatsapp import link_card


def test_card_has_no_thumbnail(monkeypatch) -> None:
    monkeypatch.setattr(link_card, "link_preview",
                        lambda url: SimpleNamespace(title="Be My Eyes", description="Live video beta"))
    msg = link_card.text_with_card("Register: https://bemyeyes.com/live-video-beta #bemyeyes")
    ext = msg.extendedTextMessage
    assert (ext.title, ext.description, ext.matchedText) == ("Be My Eyes", "Live video beta",
                                                             "https://bemyeyes.com/live-video-beta")
    assert not ext.JPEGThumbnail and not ext.thumbnailDirectPath and not ext.mediaKey


def test_no_link_or_unreadable_page_means_plain_text(monkeypatch) -> None:
    assert link_card.text_with_card("no link here") is None

    def boom(url):
        raise OSError("offline")
    monkeypatch.setattr(link_card, "link_preview", boom)
    assert link_card.text_with_card("see https://example.com") is None
