"""WhatsApp ids (JIDs): parse what an agent typed and print them back as text.

Forms: 919876543210@s.whatsapp.net (person), 1203...@g.us (group),
123...@lid (linked-device id, not a phone number), status@broadcast, ...@newsletter.
"""
from __future__ import annotations

import re

from neonize.proto.Neonize_pb2 import JID

USER_SERVER = "s.whatsapp.net"
GROUP_SERVER = "g.us"


def make(user: str, server: str) -> JID:
    return JID(User=user, Server=server, Device=0, RawAgent=0, Integrator=0, IsEmpty=False)


def parse(text: str) -> JID | None:
    """A JID from a phone number (+91 98765-43210), a full JID string, or None if neither."""
    value = text.strip()
    if "@" in value:
        user, server = value.rsplit("@", 1)
        user = user.split(":", 1)[0]  # drop a device suffix like 9198...:12
        if server == "c.us":
            server = USER_SERVER
        return make(user, server)
    digits = re.sub(r"[\s\-()+]", "", value)
    if digits.isdigit() and 6 <= len(digits) <= 16:
        return make(digits, USER_SERVER)
    return None


def to_str(jid: JID | None) -> str | None:
    if jid is None or not jid.User and not jid.Server:
        return None
    return f"{jid.User}@{jid.Server}" if jid.User else jid.Server


def kind(jid_text: str) -> str:
    server = jid_text.rsplit("@", 1)[-1]
    return {
        GROUP_SERVER: "group",
        USER_SERVER: "user",
        "lid": "user",
        "broadcast": "broadcast",
        "newsletter": "channel",
    }.get(server, server)


def non_device(jid: JID) -> JID:
    return make(jid.User, jid.Server)
