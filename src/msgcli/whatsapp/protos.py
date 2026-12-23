"""neonize's event protos are proto2 with many `required` fields. Events we build ourselves
(history sync, our own sent messages) leave most of them unset, which makes them impossible to
serialize. complete() fills every unset required field with its default, recursively."""
from __future__ import annotations

from google.protobuf.descriptor import FieldDescriptor
from google.protobuf.message import Message


def _is_required(field: FieldDescriptor) -> bool:
    is_required = getattr(field, "is_required", None)
    if is_required is not None:
        return bool(is_required)
    return field.label == FieldDescriptor.LABEL_REQUIRED


def _is_repeated(field: FieldDescriptor) -> bool:
    is_repeated = getattr(field, "is_repeated", None)
    if is_repeated is not None:
        return bool(is_repeated)
    return field.label == FieldDescriptor.LABEL_REPEATED


def complete(msg: Message) -> Message:
    for field in msg.DESCRIPTOR.fields:
        if _is_repeated(field):
            if field.type == FieldDescriptor.TYPE_MESSAGE:
                for item in getattr(msg, field.name):
                    complete(item)
            continue
        if field.type == FieldDescriptor.TYPE_MESSAGE:
            if msg.HasField(field.name):
                complete(getattr(msg, field.name))
            elif _is_required(field):
                getattr(msg, field.name).SetInParent()
                complete(getattr(msg, field.name))
        elif _is_required(field) and not msg.HasField(field.name):
            setattr(msg, field.name, field.default_value)
    return msg
