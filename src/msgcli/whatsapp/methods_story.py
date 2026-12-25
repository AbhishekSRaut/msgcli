"""Daemon methods for WhatsApp stories (the "Status" tab): who sees them, post, list own, delete."""
from __future__ import annotations

import time
from typing import Any

from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import ExtendedTextMessage, Message

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file, media_kind
from msgcli.whatsapp import jids, methods_send, targets
from msgcli.whatsapp.daemon import Daemon

STORY_CHAT = "status@broadcast"
LIFETIME_S = 24 * 3600
TEXT_COLOUR = 0xFFFFFFFF
BACKGROUND = 0xFF1F3B57  # dark blue, white text
PRIVACY = {1: "contacts", 2: "contacts_except", 3: "only_share_with"}


def story_audience(d: Daemon) -> dict[str, Any]:
    """The phone's status privacy setting, and how many people that is."""
    targets.require_connected(d)
    settings = list(d.client.get_status_privacy())
    if not settings:
        raise CliError("privacy_unknown", "WhatsApp did not return the status privacy setting.")
    chosen = next((s for s in settings if s.IsDefault), settings[0])
    mode = PRIVACY.get(chosen.Type, str(chosen.Type))
    listed = {_person(d, j) for j in chosen.List}
    if mode == "only_share_with":
        people = listed
    else:  # the engine sends to saved contacts only, not to everyone who ever wrote
        people = {_person(d, c.JID) for c in d.client.contact.get_all_contacts() if c.Info.FullName}
        if mode == "contacts_except":
            people -= listed
    return {"privacy": mode, "people": len(people), "listed": len(listed)}


def _person(d: Daemon, jid: Any) -> str:
    return jids.to_str(d.lids.to_pn(jids.non_device(jid))) or ""


def story_post(d: Daemon, text: str | None = None, path: str | None = None) -> dict[str, Any]:
    """A photo or video with TEXT as its caption, or TEXT alone on a coloured background."""
    targets.require_connected(d)
    if path:
        kind = media_kind(existing_file(path))
        if kind not in ("image", "video"):
            raise CliError("bad_kind", f"A story can be a photo, a video or text, not {kind}.")
    elif not text:
        raise CliError("nothing_to_send", "Give TEXT and/or --file.")
    audience = story_audience(d)
    if not audience["people"]:
        raise CliError("no_audience", "The status privacy setting on the phone leaves nobody to share with.")
    if path:
        sent = methods_send.send_file(d, STORY_CHAT, path, caption=text)
    else:
        body = Message(extendedTextMessage=ExtendedTextMessage(text=text, textArgb=TEXT_COLOUR,
                                                               backgroundArgb=BACKGROUND))
        sent = methods_send.record_sent(d, STORY_CHAT, d.client.send_message(jids.parse(STORY_CHAT), body))
    return {**sent, "audience": audience}


def story_list(d: Daemon) -> list[dict[str, Any]]:
    """Your own stories from the last 24 hours that are not deleted."""
    since = int(time.time()) - LIFETIME_S
    return [m for m in d.store.messages(STORY_CHAT, limit=5000, after=since) if m["from_me"] and not m["deleted"]]


def story_delete(d: Daemon, id: str) -> dict[str, Any]:  # noqa: A002
    targets.require_connected(d)
    if not targets.message(d, id, STORY_CHAT).Info.MessageSource.IsFromMe:
        raise CliError("not_own_message", "You can only delete your own stories.")
    return methods_send.delete(d, STORY_CHAT, id)


METHODS = {f.__name__: f for f in (story_audience, story_post, story_list, story_delete)}
