# `tg` command reference (Telegram)

Generated from `tg --help` by `scripts/gen_command_docs.py`. Do not edit by hand.

## `tg archive`

```text
Usage: tg archive [OPTIONS] CHAT

  Archive a chat into the archived folder. Example: tg archive 'Old Project'

Options:
  --help  Show this message and exit.
```

## `tg archiver`

```text
Usage: tg archiver [OPTIONS] COMMAND [ARGS]...

  The archiver: a saved copy of every Telegram message (kept even after edits/deletes). Never saves
  media files.

Options:
  --help  Show this message and exit.

Commands:
  run     Run the archiver until stopped (the msgcli-tg-archive service runs this).
  search  Search the saved archive (works for deleted/edited messages too).
  stats   How much the archive holds.
```

## `tg archiver run`

```text
Usage: tg archiver run [OPTIONS]

  Run the archiver until stopped (the msgcli-tg-archive service runs this).

Options:
  --help  Show this message and exit.
```

## `tg archiver search`

```text
Usage: tg archiver search [OPTIONS]

  Search the saved archive (works for deleted/edited messages too). Example: tg archiver search
  --chat @alice --deleted-only

Options:
  --chat TEXT      Only this chat (resolved through Telegram).
  --query TEXT     Text to look for (current or original text).
  --since TEXT     ISO date/time.
  --deleted-only
  --limit INTEGER  [default: 50]
  --help           Show this message and exit.
```

## `tg archiver stats`

```text
Usage: tg archiver stats [OPTIONS]

  How much the archive holds.

Options:
  --help  Show this message and exit.
```

## `tg block`

```text
Usage: tg block [OPTIONS] USER

  Block a user. Example: tg block @spammer

Options:
  --help  Show this message and exit.
```

## `tg chats`

```text
Usage: tg chats [OPTIONS]

  List recent chats/dialogs. Example: tg chats --limit 20 --unread-only --type group

Options:
  --limit INTEGER                 Maximum number of chats to return.  [default: 50]
  --archived                      List archived chats instead of the main chat list.
  --unread-only                   Only include chats with unread messages.
  --type [user|group|supergroup|channel]
                                  Filter by chat type.
  --help                          Show this message and exit.
```

## `tg contact`

```text
Usage: tg contact [OPTIONS] CHAT PHONE FIRST_NAME [LAST_NAME]

  Send a contact card. Example: tg contact @alice +919876543210 Ada Lovelace

Options:
  --help  Show this message and exit.
```

## `tg contacts`

```text
Usage: tg contacts [OPTIONS]

  List saved Telegram contacts. Example: tg contacts --limit 200

Options:
  --limit INTEGER  Maximum number of contacts to return.  [default: 500]
  --help           Show this message and exit.
```

## `tg create-channel`

```text
Usage: tg create-channel [OPTIONS] TITLE

  Create a broadcast channel or supergroup. Example: tg create-channel 'Notes' --megagroup

Options:
  --about TEXT  Channel or supergroup description.
  --megagroup   Create a supergroup instead of a broadcast channel.
  --help        Show this message and exit.
```

## `tg create-group`

```text
Usage: tg create-group [OPTIONS] TITLE USER

  Create a basic group chat. Example: tg create-group 'Trip' @alice @bob

Options:
  --help  Show this message and exit.
```

## `tg delete`

```text
Usage: tg delete [OPTIONS] CHAT ID

  Delete messages from a chat. Example: tg delete @alice 42 43

Options:
  --for-me-only  Delete only for your own account instead of revoking.
  --help         Show this message and exit.
```

## `tg delete-chat`

```text
Usage: tg delete-chat [OPTIONS] CHAT

  Delete a dialog/chat from your chat list. Example: tg delete-chat @spam

Options:
  --help  Show this message and exit.
```

## `tg download`

```text
Usage: tg download [OPTIONS] CHAT ID

  Download media from one or more messages. Example: tg download @alice 42 43 --out ./files

Options:
  --out TEXT  Destination directory for downloaded files.
  --help      Show this message and exit.
```

## `tg download-all`

```text
Usage: tg download-all [OPTIONS] CHAT

  Download matching media from chat history. Example: tg download-all @group --type photo --limit 50

Options:
  --limit INTEGER                 Maximum number of files to download.  [default: 100]
  --type [photo|video|document|audio|voice|any]
                                  Filter by media type.  [default: any]
  --since TEXT                    Stop at messages older than this ISO date/datetime (UTC if naive).
  --out TEXT                      Destination directory for downloaded files.
  --help                          Show this message and exit.
```

## `tg edit`

```text
Usage: tg edit [OPTIONS] CHAT ID TEXT

  Edit an existing message. Example: tg edit @alice 42 'Updated text'

Options:
  --parse-mode [md|html|none]  Text formatting mode.  [default: md]
  --help                       Show this message and exit.
```

## `tg forward`

```text
Usage: tg forward [OPTIONS] FROM_CHAT ID

  Forward messages to another chat. Example: tg forward @src 10 11 --to @dst --drop-author

Options:
  --to CHAT      Destination chat.  [required]
  --drop-author  Copy without the 'Forwarded from' header.
  --help         Show this message and exit.
```

## `tg get`

```text
Usage: tg get [OPTIONS] CHAT ID

  Fetch specific messages by ID (missing IDs return null). Example: tg get @alice 10 11 12

Options:
  --help  Show this message and exit.
```

## `tg invite`

```text
Usage: tg invite [OPTIONS] CHAT USER

  Invite users to a group or channel. Example: tg invite @mygroup @alice @bob

Options:
  --help  Show this message and exit.
```

## `tg invite-link`

```text
Usage: tg invite-link [OPTIONS] CHAT

  Export an invite link for a group or channel. Example: tg invite-link @mygroup

Options:
  --help  Show this message and exit.
```

## `tg join`

```text
Usage: tg join [OPTIONS] TARGET

  Join a public channel/group or an invite link. Example: tg join https://t.me/+AbCdEf

Options:
  --help  Show this message and exit.
```

## `tg kick`

```text
Usage: tg kick [OPTIONS] CHAT USER

  Kick/remove a user from a group or channel. Example: tg kick @mygroup @spammer

Options:
  --help  Show this message and exit.
```

## `tg leave`

```text
Usage: tg leave [OPTIONS] CHAT

  Leave a group or channel. Example: tg leave @oldgroup

Options:
  --help  Show this message and exit.
```

## `tg listen`

```text
Usage: tg listen [OPTIONS]

  Stream incoming, edited, and deleted messages as JSON lines. Example: tg listen --incoming-only
  --timeout 60

Options:
  --chat TEXT      Watch only this chat (repeatable).
  --incoming-only  Only emit incoming messages (ignore your own).
  --timeout FLOAT  Stop after N seconds (0 = forever).  [default: 0.0]
  --download       Download attached media automatically.
  --out TEXT       Destination directory when using --download.
  --help           Show this message and exit.
```

## `tg location`

```text
Usage: tg location [OPTIONS] CHAT LAT LON

  Send a geographic location pin. Example: tg location @alice 28.6139 77.2090

Options:
  --help  Show this message and exit.
```

## `tg login`

```text
Usage: tg login [OPTIONS]

  Log in. Step 1: tg login --phone +91XXXXXXXXXX (sends a code). Step 2: tg login --phone
  +91XXXXXXXXXX --code 12345 [--password 2FA].

Options:
  --phone TEXT     Phone number in international format.  [required]
  --code TEXT      Login code Telegram sent you (step 2).
  --password TEXT  Two-step verification password, if the account has one.
  --help           Show this message and exit.
```

## `tg logout`

```text
Usage: tg logout [OPTIONS]

  Log out and invalidate this session on Telegram's side.

Options:
  --help  Show this message and exit.
```

## `tg members`

```text
Usage: tg members [OPTIONS] CHAT

  List members of a group or channel. Example: tg members @mygroup --admins

Options:
  --limit INTEGER  Maximum number of members to return.  [default: 200]
  --search TEXT    Filter members by name or username.
  --admins         Only list administrators.
  --help           Show this message and exit.
```

## `tg messages`

```text
Usage: tg messages [OPTIONS] CHAT

  Read messages from a chat. Example: tg messages @alice --limit 20 --since 2026-01-01

Options:
  --limit INTEGER      Maximum number of messages to return.  [default: 50]
  --offset-id INTEGER  Return messages older than this message ID.  [default: 0]
  --min-id INTEGER     Return messages newer than this message ID.  [default: 0]
  --from TEXT          Filter to messages sent by this user.
  --since TEXT         Stop at messages older than this ISO date/datetime (UTC if naive).
  --reverse            Return oldest messages first.
  --media-only         Only include messages that contain media.
  --help               Show this message and exit.
```

## `tg mute`

```text
Usage: tg mute [OPTIONS] CHAT

  Mute (or unmute) notifications for a chat. Example: tg mute @news

Options:
  --unmute  Unmute notifications instead of muting.
  --help    Show this message and exit.
```

## `tg pin`

```text
Usage: tg pin [OPTIONS] CHAT ID

  Pin or unpin a message in a chat. Example: tg pin @group 42 --notify

Options:
  --unpin   Unpin the message instead of pinning.
  --notify  Notify chat members when pinning.
  --help    Show this message and exit.
```

## `tg poll`

```text
Usage: tg poll [OPTIONS] CHAT QUESTION OPTION

  Send a poll or quiz. Example: tg poll @group 'Lunch?' Pizza Sushi Tacos --multiple

Options:
  --multiple              Allow selecting multiple answers.
  --quiz-answer INTEGER   Zero-based index of the correct option (creates a quiz).
  --anonymous / --public  Keep voters anonymous or show them.  [default: anonymous]
  --help                  Show this message and exit.
```

## `tg profile-photo`

```text
Usage: tg profile-photo [OPTIONS] CHAT

  Download a chat or user's profile photo. Example: tg profile-photo @alice

Options:
  --out TEXT  Destination directory for the profile photo.
  --help      Show this message and exit.
```

## `tg react`

```text
Usage: tg react [OPTIONS] CHAT ID EMOJI

  React to a message with an emoji (use '' or 'none' to remove). Example: tg react @alice 42 👍

Options:
  --help  Show this message and exit.
```

## `tg read`

```text
Usage: tg read [OPTIONS] CHAT

  Mark all messages in a chat as read. Example: tg read @alice

Options:
  --help  Show this message and exit.
```

## `tg replies`

```text
Usage: tg replies [OPTIONS] CHAT ID

  Read replies/comments in a message thread. Example: tg replies @channel 42 --limit 30

Options:
  --limit INTEGER  Maximum number of replies to return.  [default: 50]
  --help           Show this message and exit.
```

## `tg reply`

```text
Usage: tg reply [OPTIONS] CHAT ID TEXT

  Reply to a specific message. Example: tg reply @alice 42 'Sounds good!'

Options:
  --parse-mode [md|html|none]  Text formatting mode.  [default: md]
  --help                       Show this message and exit.
```

## `tg resolve`

```text
Usage: tg resolve [OPTIONS] CHAT

  Resolve a username, phone, id, t.me link, or chat title to its Telegram entity. Example: tg
  resolve @telegram

Options:
  --help  Show this message and exit.
```

## `tg search`

```text
Usage: tg search [OPTIONS] QUERY

  Search messages globally or within one chat. Example: tg search invoice --chat @billing --limit 20

Options:
  --chat TEXT      Limit search to this chat.
  --limit INTEGER  Maximum number of matches to return.  [default: 50]
  --help           Show this message and exit.
```

## `tg send`

```text
Usage: tg send [OPTIONS] CHAT [TEXT]

  Send a message and/or files to a chat (use '-' as TEXT to read stdin). Example: tg send @alice
  'Hello!' --silent

Options:
  --file TEXT                  File path to send (repeat for an album).
  --reply-to INTEGER           Reply to this message ID.
  --silent                     Send without notification sound.
  --parse-mode [md|html|none]  Text formatting mode.  [default: md]
  --schedule TEXT              Schedule send time as an ISO datetime (UTC if naive).
  --no-preview                 Disable web page link previews.
  --voice                      Send audio file as a voice note.
  --video-note                 Send video file as a round video note.
  --force-document             Send media files uncompressed as documents.
  --help                       Show this message and exit.
```

## `tg set-profile`

```text
Usage: tg set-profile [OPTIONS]

  Update your profile name, bio, or profile photo. Example: tg set-profile --bio 'Available'

Options:
  --first-name TEXT  New first name.
  --last-name TEXT   New last name.
  --bio TEXT         New bio/about text.
  --photo TEXT       Local image path to upload as your profile photo.
  --help             Show this message and exit.
```

## `tg status`

```text
Usage: tg status [OPTIONS]

  Check configuration and whether the session is logged in (never fails).

Options:
  --help  Show this message and exit.
```

## `tg typing`

```text
Usage: tg typing [OPTIONS] CHAT

  Send a chat action indicator (typing, recording, etc.). Example: tg typing @alice --seconds 3

Options:
  --action [typing|record-audio|upload-photo|upload-document|cancel]
                                  Chat action to broadcast.  [default: typing]
  --seconds FLOAT                 How long to show the action.  [default: 5.0]
  --help                          Show this message and exit.
```

## `tg unarchive`

```text
Usage: tg unarchive [OPTIONS] CHAT

  Move a chat back out of the archived folder. Example: tg unarchive 'Old Project'

Options:
  --help  Show this message and exit.
```

## `tg unblock`

```text
Usage: tg unblock [OPTIONS] USER

  Unblock a user. Example: tg unblock @alice

Options:
  --help  Show this message and exit.
```

## `tg unread`

```text
Usage: tg unread [OPTIONS]

  List chats with unread messages along with their latest unread messages. Example: tg unread
  --limit 10 --per-chat 5

Options:
  --limit INTEGER     Maximum number of unread chats to return.  [default: 20]
  --per-chat INTEGER  Maximum unread messages per chat.  [default: 20]
  --help              Show this message and exit.
```

## `tg whoami`

```text
Usage: tg whoami [OPTIONS]

  Show the logged-in account.

Options:
  --help  Show this message and exit.
```
