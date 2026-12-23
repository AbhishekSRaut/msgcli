# `mail` command reference (Gmail)

Generated from `mail --help` by `scripts/gen_command_docs.py`. Do not edit by hand.

## `mail archive`

```text
Usage: mail archive [OPTIONS] UIDS...

  Archive one or more messages (moves them to [Gmail]/All Mail). Example: mail archive 12345 12346

Options:
  --folder TEXT  Source folder name or alias.  [default: inbox]
  --help         Show this message and exit.
```

## `mail delete`

```text
Usage: mail delete [OPTIONS] UIDS...

  Move one or more messages to [Gmail]/Trash (recoverable for 30 days; never expunges permanently).
  Example: mail delete 12345 --folder inbox

Options:
  --folder TEXT  Source folder name or alias.  [default: inbox]
  --help         Show this message and exit.
```

## `mail download`

```text
Usage: mail download [OPTIONS] UID

  Download attachments from a message by UID. Saves all unless --index is given. Example: mail
  download 12345 --folder inbox --index 0

Options:
  --folder TEXT    Folder where UID lives.  [default: inbox]
  --index INTEGER  Attachment index from 'mail read' (repeat for multiple).
  --out TEXT       Destination directory (default: data/mail/downloads/<subject>_<uid>).
  --help           Show this message and exit.
```

## `mail folders`

```text
Usage: mail folders [OPTIONS]

  List Gmail folders (mailboxes). Example: mail folders

Options:
  --help  Show this message and exit.
```

## `mail forward`

```text
Usage: mail forward [OPTIONS] UID [BODY]

  Forward a message by UID, attaching the original as message/rfc822. Use '-' as BODY to read from
  stdin. Example: mail forward 12345 --to bob@example.com 'FYI'

Options:
  --to TEXT      Recipient email address (repeat for multiple).
  --folder TEXT  Folder where UID lives.  [default: inbox]
  --help         Show this message and exit.
```

## `mail list`

```text
Usage: mail list [OPTIONS]

  List messages newest first without marking them as read. Example: mail list --folder inbox
  --unread --limit 10

Options:
  --folder TEXT    Folder name or alias (inbox/sent/all/trash/spam/drafts/starred/important).
                   [default: inbox]
  --limit INTEGER  Maximum number of newest messages to return.  [default: 20]
  --unread         Only include unread messages.
  --from TEXT      Filter by sender address or name.
  --to TEXT        Filter by recipient address or name.
  --subject TEXT   Filter by substring in subject.
  --since TEXT     Only messages on/after this ISO date (e.g. 2026-12-01).
  --before TEXT    Only messages before this ISO date (e.g. 2026-12-20).
  --query TEXT     Gmail search query via X-GM-RAW (e.g. 'has:attachment newer_than:7d').
  --help           Show this message and exit.
```

## `mail mark`

```text
Usage: mail mark [OPTIONS] UIDS...

  Update read/star flags on one or more UIDs (specify exactly one flag). Example: mail mark 12345
  12346 --read

Options:
  --folder TEXT  Folder where UIDs live.  [default: inbox]
  --read         Mark as read (+\Seen).
  --unread       Mark as unread (-\Seen).
  --star         Star (+\Flagged).
  --unstar       Remove star (-\Flagged).
  --help         Show this message and exit.
```

## `mail move`

```text
Usage: mail move [OPTIONS] UIDS...

  Move one or more UIDs to another folder (aliases accepted). Example: mail move 12345 --to all

Options:
  --to TEXT      Destination folder name or alias.  [required]
  --folder TEXT  Source folder name or alias.  [default: inbox]
  --help         Show this message and exit.
```

## `mail read`

```text
Usage: mail read [OPTIONS] UID

  Read one message by UID (does not mark as read unless --mark-read is set). Example: mail read
  12345 --folder inbox --html

Options:
  --folder TEXT  Folder name or alias.  [default: inbox]
  --mark-read    Mark the message as read (\Seen).
  --html         Include the raw HTML body in the output.
  --help         Show this message and exit.
```

## `mail reply`

```text
Usage: mail reply [OPTIONS] UID [BODY]

  Reply to a message by UID, preserving threading headers and quoting the original. Use '-' as BODY
  to read from stdin. Example: mail reply 12345 'Thanks!' --all

Options:
  --folder TEXT  Folder where UID lives.  [default: inbox]
  --all          Reply to all original To/Cc recipients (excluding yourself).
  --attach TEXT  Local file path to attach (repeat for multiple).
  --html         Treat BODY as HTML (with auto plain-text fallback).
  --help         Show this message and exit.
```

## `mail send`

```text
Usage: mail send [OPTIONS] [BODY]

  Send an email via Gmail SMTP. Use '-' as BODY to read from stdin. Example: mail send --to
  alice@example.com --subject Hi 'Hello Alice'

Options:
  --to TEXT       Recipient email address (repeat for multiple).
  --subject TEXT  Email subject line.
  --cc TEXT       CC email address (repeat for multiple).
  --bcc TEXT      BCC email address (not written to headers).
  --attach TEXT   Local file path to attach (repeat for multiple).
  --html          Treat BODY as HTML (with auto plain-text fallback).
  --help          Show this message and exit.
```

## `mail status`

```text
Usage: mail status [OPTIONS]

  Check Gmail credentials and inbox counts (never fails). Example: mail status

Options:
  --help  Show this message and exit.
```

## `mail thread`

```text
Usage: mail thread [OPTIONS] UID

  Fetch all messages in a Gmail thread (oldest first) via X-GM-THRID. Example: mail thread 12345
  --folder inbox

Options:
  --folder TEXT  Folder where UID lives.  [default: inbox]
  --help         Show this message and exit.
```

## `mail unread`

```text
Usage: mail unread [OPTIONS]

  List unread messages in the inbox. Example: mail unread --limit 20

Options:
  --limit INTEGER  Maximum number of unread messages to return.  [default: 20]
  --help           Show this message and exit.
```
