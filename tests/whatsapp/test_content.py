"""Unit tests for msgcli.whatsapp.content."""
from __future__ import annotations

from neonize.proto.waCommon.WACommon_pb2 import MessageKey
from neonize.proto.waE2E.WAWebProtobufsE2E_pb2 import (
    AudioMessage,
    ContextInfo,
    ExtendedTextMessage,
    FutureProofMessage,
    ImageMessage,
    LocationMessage,
    Message,
    ReactionMessage,
)

from msgcli.whatsapp import content


def test_describe_plain_conversation() -> None:
    msg = Message(conversation="hello world")
    info = content.describe(msg)
    assert info["type"] == "text"
    assert info["text"] == "hello world"
    assert info["media"] is None
    assert info["quoted_id"] is None


def test_describe_extended_text_with_quote() -> None:
    msg = Message(
        extendedTextMessage=ExtendedTextMessage(
            text="reply text",
            contextInfo=ContextInfo(stanzaID="ABC123"),
        )
    )
    info = content.describe(msg)
    assert info["type"] == "text"
    assert info["text"] == "reply text"
    assert info["quoted_id"] == "ABC123"
    assert info["media"] is None


def test_describe_image_with_caption_and_mimetype() -> None:
    msg = Message(
        imageMessage=ImageMessage(
            caption="sunset",
            mimetype="image/jpeg",
            fileLength=4096,
        )
    )
    info = content.describe(msg)
    assert info["type"] == "image"
    assert info["text"] == "sunset"
    assert info["media"] == {
        "kind": "image",
        "mime": "image/jpeg",
        "size": 4096,
        "name": None,
        "seconds": None,
    }


def test_describe_audio_ptt_is_voice() -> None:
    msg = Message(
        audioMessage=AudioMessage(
            PTT=True,
            mimetype="audio/ogg; codecs=opus",
            seconds=12,
        )
    )
    info = content.describe(msg)
    assert info["type"] == "voice"
    assert info["media"] is not None
    assert info["media"]["kind"] == "voice"
    assert info["media"]["mime"] == "audio/ogg; codecs=opus"
    assert info["media"]["seconds"] == 12


def test_describe_unwraps_ephemeral_message() -> None:
    inner = Message(conversation="disappearing text")
    wrapped = Message(ephemeralMessage=FutureProofMessage(message=inner))
    info = content.describe(wrapped)
    assert info["type"] == "text"
    assert info["text"] == "disappearing text"


def test_describe_reaction_message() -> None:
    msg = Message(
        reactionMessage=ReactionMessage(
            key=MessageKey(ID="TARGET_ID"),
            text="👍",
        )
    )
    info = content.describe(msg)
    assert info["type"] == "reaction"
    assert info["text"] == "👍"
    assert info["quoted_id"] == "TARGET_ID"


def test_describe_location_message() -> None:
    msg = Message(
        locationMessage=LocationMessage(
            degreesLatitude=19.076,
            degreesLongitude=72.8777,
            name="Mumbai",
        )
    )
    info = content.describe(msg)
    assert info["type"] == "location"
    assert info["location"] == {"lat": 19.076, "lon": 72.8777, "name": "Mumbai"}
