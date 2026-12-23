"""Sending commands: send, reply, forward."""
from __future__ import annotations

import email.message
import email.utils

import click

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file, safe_name
from msgcli.core.output import json_command
from msgcli.core.text_input import read_text
from msgcli.mail import connection, parse
from msgcli.mail.cmd_read import fetch_one


def register(cli: click.Group) -> None:
    cli.add_command(send)
    cli.add_command(reply)
    cli.add_command(forward)


def _reply_subject(orig_subject: str) -> str:
    clean = orig_subject.strip()
    if clean.lower().startswith("re:"):
        return clean
    return f"Re: {clean}" if clean else "Re:"


def _forward_subject(orig_subject: str) -> str:
    clean = orig_subject.strip()
    low = clean.lower()
    if low.startswith("fwd:") or low.startswith("fw:"):
        return clean
    return f"Fwd: {clean}" if clean else "Fwd:"


def _merge_references(orig_refs: str, orig_msg_id: str) -> str | None:
    tokens = [t for t in orig_refs.split() if t]
    if orig_msg_id and orig_msg_id not in tokens:
        tokens.append(orig_msg_id)
    return " ".join(tokens) if tokens else None


def _unique_addrs(pairs: list[tuple[str, str]], exclude: set[str]) -> list[str]:
    result: list[str] = []
    seen = {addr.lower() for addr in exclude}
    for name, addr in pairs:
        addr = addr.strip()
        if not addr:
            continue
        key = addr.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(email.utils.formataddr((name, addr)) if name else addr)
    return result


def _envelope_addrs(formatted: list[str]) -> list[str]:
    return [addr for _, addr in email.utils.getaddresses(formatted) if addr]


def _quote_original(orig: email.message.Message) -> str:
    when = parse.decode_header_value(orig.get("Date"))
    sender = parse.decode_header_value(orig.get("From"))
    plain, _ = parse.text_body(orig)
    header = f"On {when}, {sender} wrote:" if when else f"{sender} wrote:"
    quoted = "\n".join(f"> {line}" if line else ">" for line in plain.splitlines())
    return f"{header}\n{quoted}" if quoted else header


@click.command(
    help=(
        "Send an email via Gmail SMTP. Use '-' as BODY to read from stdin. "
        "Example: mail send --to alice@example.com --subject Hi 'Hello Alice'"
    ),
)
@click.option("--to", "to_addrs", multiple=True, help="Recipient email address (repeat for multiple).")
@click.option("--subject", default="", help="Email subject line.")
@click.argument("body", required=False, default="")
@click.option("--cc", "cc_addrs", multiple=True, help="CC email address (repeat for multiple).")
@click.option("--bcc", "bcc_addrs", multiple=True, help="BCC email address (not written to headers).")
@click.option("--attach", "attach_paths", multiple=True, help="Local file path to attach (repeat for multiple).")
@click.option("--html", is_flag=True, help="Treat BODY as HTML (with auto plain-text fallback).")
@json_command
def send(
    to_addrs: tuple[str, ...],
    subject: str,
    body: str,
    cc_addrs: tuple[str, ...],
    bcc_addrs: tuple[str, ...],
    attach_paths: tuple[str, ...],
    html: bool,
) -> dict:
    body_text = read_text(body) or ""
    if not to_addrs:
        raise CliError("bad_mail", "At least one --to recipient is required.")
    if not subject.strip() and not body_text.strip():
        raise CliError("bad_mail", "Provide a --subject or a message body.")
    files = [existing_file(path) for path in attach_paths]

    sender, _ = connection.credentials()
    msg = parse.build_message(
        sender=sender,
        to=to_addrs,
        cc=cc_addrs,
        bcc=bcc_addrs,
        subject=subject,
        body=body_text,
        html=html,
        attach_paths=files,
    )
    envelope = list(to_addrs) + list(cc_addrs) + list(bcc_addrs)
    with connection.smtp() as conn:
        conn.send_message(msg, to_addrs=envelope)
    return {
        "sent": True,
        "to": list(to_addrs),
        "cc": list(cc_addrs),
        "bcc": list(bcc_addrs),
        "subject": subject,
        "message_id": msg["Message-ID"],
        "attachments": [f.name for f in files],
    }


@click.command(
    help=(
        "Reply to a message by UID, preserving threading headers and quoting the original. "
        "Use '-' as BODY to read from stdin. Example: mail reply 12345 'Thanks!' --all"
    ),
)
@click.argument("uid")
@click.argument("body", required=False, default="")
@click.option("--folder", default="inbox", show_default=True, help="Folder where UID lives.")
@click.option("--all", "reply_all", is_flag=True, help="Reply to all original To/Cc recipients (excluding yourself).")
@click.option("--attach", "attach_paths", multiple=True, help="Local file path to attach (repeat for multiple).")
@click.option("--html", is_flag=True, help="Treat BODY as HTML (with auto plain-text fallback).")
@json_command
def reply(
    uid: str,
    body: str,
    folder: str,
    reply_all: bool,
    attach_paths: tuple[str, ...],
    html: bool,
) -> dict:
    body_text = read_text(body) or ""
    files = [existing_file(path) for path in attach_paths]
    sender, _ = connection.credentials()

    with connection.imap() as conn:
        _, _, orig = fetch_one(conn, uid, folder, readonly=True)

    primary_raw = parse.decode_header_value(orig.get("Reply-To")) or parse.decode_header_value(orig.get("From"))
    to_list = _unique_addrs(email.utils.getaddresses([primary_raw]), set())
    if not to_list:
        raise CliError("bad_mail", f"Message UID {uid} has no Reply-To or From address.")

    cc_list: list[str] = []
    if reply_all:
        orig_to = parse.decode_header_value(orig.get("To"))
        orig_cc = parse.decode_header_value(orig.get("Cc"))
        exclude = {sender.lower(), *(addr.lower() for addr in _envelope_addrs(to_list))}
        cc_list = _unique_addrs(email.utils.getaddresses([orig_to, orig_cc]), exclude)

    orig_subject = parse.decode_header_value(orig.get("Subject"))
    subject = _reply_subject(orig_subject)
    orig_msg_id = parse.decode_header_value(orig.get("Message-ID"))
    orig_refs = parse.decode_header_value(orig.get("References"))
    in_reply_to = orig_msg_id or None
    references = _merge_references(orig_refs, orig_msg_id)

    quoted = _quote_original(orig)
    if html:
        escaped_quote = quoted.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        full_body = f"{body_text}<br><br><blockquote>{escaped_quote.replace(chr(10), '<br>')}</blockquote>"
    else:
        full_body = f"{body_text}\n\n{quoted}" if body_text else quoted

    msg = parse.build_message(
        sender=sender,
        to=to_list,
        cc=cc_list,
        bcc=(),
        subject=subject,
        body=full_body,
        html=html,
        attach_paths=files,
        in_reply_to=in_reply_to,
        references=references,
    )
    envelope = _envelope_addrs(to_list) + _envelope_addrs(cc_list)
    with connection.smtp() as conn:
        conn.send_message(msg, to_addrs=envelope)
    return {
        "sent": True,
        "to": to_list,
        "cc": cc_list,
        "bcc": [],
        "subject": subject,
        "message_id": msg["Message-ID"],
        "in_reply_to": in_reply_to,
        "attachments": [f.name for f in files],
    }


@click.command(
    help=(
        "Forward a message by UID, attaching the original as message/rfc822. "
        "Use '-' as BODY to read from stdin. Example: mail forward 12345 --to bob@example.com 'FYI'"
    ),
)
@click.argument("uid")
@click.option("--to", "to_addrs", multiple=True, help="Recipient email address (repeat for multiple).")
@click.argument("body", required=False, default="")
@click.option("--folder", default="inbox", show_default=True, help="Folder where UID lives.")
@json_command
def forward(uid: str, to_addrs: tuple[str, ...], body: str, folder: str) -> dict:
    body_text = read_text(body) or ""
    if not to_addrs:
        raise CliError("bad_mail", "At least one --to recipient is required.")
    sender, _ = connection.credentials()

    with connection.imap() as conn:
        _, _, orig = fetch_one(conn, uid, folder, readonly=True)

    orig_subject = parse.decode_header_value(orig.get("Subject"))
    subject = _forward_subject(orig_subject)
    msg = parse.build_message(
        sender=sender,
        to=to_addrs,
        cc=(),
        bcc=(),
        subject=subject,
        body=body_text,
        html=False,
        attach_paths=(),
    )
    eml_name = f"{safe_name(orig_subject[:50] or f'message_{uid}')}.eml"
    msg.add_attachment(orig.as_bytes(), maintype="message", subtype="rfc822", filename=eml_name)

    with connection.smtp() as conn:
        conn.send_message(msg, to_addrs=list(to_addrs))
    return {
        "sent": True,
        "to": list(to_addrs),
        "cc": [],
        "bcc": [],
        "subject": subject,
        "message_id": msg["Message-ID"],
        "forwarded_uid": str(uid),
    }
