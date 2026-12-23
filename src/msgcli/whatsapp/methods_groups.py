"""Daemon methods for groups and the block list."""
from __future__ import annotations

from typing import Any

from neonize.utils.enum import BlocklistAction, ParticipantChange

from msgcli.core.errors import CliError
from msgcli.whatsapp import jids, targets
from msgcli.whatsapp.daemon import Daemon


def _group(d: Daemon, chat: str) -> Any:
    jid = targets.chat(d, chat)
    if jid.Server != jids.GROUP_SERVER:
        raise CliError("not_a_group", f"{jids.to_str(jid)} is not a group.")
    return jid


def _info(d: Daemon, g: Any) -> dict[str, Any]:
    jid = jids.to_str(g.JID) or ""
    d.store.save_chat(jid, name=g.GroupName.Name or None)
    return {"jid": jid, "name": g.GroupName.Name, "topic": g.GroupTopic.Topic, "owner": jids.to_str(g.OwnerJID),
            "announce_only": g.GroupAnnounce.IsAnnounce, "locked": g.GroupLocked.isLocked,
            "created": g.GroupCreated, "participant_count": len(g.Participants)}


def groups(d: Daemon) -> list[dict[str, Any]]:
    targets.require_connected(d)
    return [_info(d, g) for g in d.client.get_joined_groups()]


def group_info(d: Daemon, chat: str) -> dict[str, Any]:
    targets.require_connected(d)
    g = d.client.get_group_info(_group(d, chat))
    data = _info(d, g)
    data["participants"] = [{"jid": jids.to_str(p.PhoneNumber) or jids.to_str(p.JID), "lid": jids.to_str(p.LID),
                             "name": d.store.name_of(jids.to_str(p.PhoneNumber) or jids.to_str(p.JID)),
                             "admin": p.IsAdmin, "super_admin": p.IsSuperAdmin} for p in g.Participants]
    return data


def create_group(d: Daemon, name: str, members: list[str]) -> dict[str, Any]:
    targets.require_connected(d)
    return _info(d, d.client.create_group(name, [targets.chat(d, m) for m in members]))


def change_members(d: Daemon, chat: str, members: list[str], action: str) -> list[dict[str, Any]]:
    """action: add | remove | promote | demote"""
    targets.require_connected(d)
    try:
        change = ParticipantChange[action.upper()]
    except KeyError as exc:
        raise CliError("bad_action", "action must be add, remove, promote or demote") from exc
    result = d.client.update_group_participants(_group(d, chat), [targets.chat(d, m) for m in members], change)
    return [{"jid": jids.to_str(p.JID), "error": p.Error or None} for p in result]


def leave_group(d: Daemon, chat: str) -> dict[str, Any]:
    targets.require_connected(d)
    jid = _group(d, chat)
    d.client.leave_group(jid)
    return {"left": jids.to_str(jid)}


def invite_link(d: Daemon, chat: str, revoke: bool = False) -> dict[str, Any]:
    targets.require_connected(d)
    return {"link": d.client.get_group_invite_link(_group(d, chat), revoke)}


def join_group(d: Daemon, link: str) -> dict[str, Any]:
    targets.require_connected(d)
    code = link.rstrip("/").rsplit("/", 1)[-1]
    return {"joined": jids.to_str(d.client.join_group_with_link(code))}


def set_group(d: Daemon, chat: str, name: str | None = None, topic: str | None = None,
              photo: str | None = None) -> dict[str, Any]:
    targets.require_connected(d)
    jid = _group(d, chat)
    if name:
        d.client.set_group_name(jid, name)
    if topic is not None:
        d.client.set_group_topic(jid, "", "", topic)
    if photo:
        d.client.set_group_photo(jid, photo)
    return {"jid": jids.to_str(jid), "name": name, "topic": topic, "photo": photo}


def block(d: Daemon, chat: str, unblock: bool = False) -> dict[str, Any]:
    targets.require_connected(d)
    jid = targets.chat(d, chat)
    d.client.update_blocklist(jid, BlocklistAction.UNBLOCK if unblock else BlocklistAction.BLOCK)
    return {"jid": jids.to_str(jid), "blocked": not unblock}


def blocklist(d: Daemon) -> list[str]:
    targets.require_connected(d)
    return [jids.to_str(j) or "" for j in d.client.get_blocklist().JIDs]


METHODS = {f.__name__: f for f in (groups, group_info, create_group, change_members, leave_group, invite_link,
                                     join_group, set_group, block, blocklist)}
