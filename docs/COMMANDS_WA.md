# `wa` command reference (WhatsApp)

Generated from `wa --help` by `scripts/gen_command_docs.py`. Do not edit by hand.

## `wa about`

```text
Usage: wa about [OPTIONS] TEXT

  Set your WhatsApp 'about' text.

Options:
  --help  Show this message and exit.
```

## `wa block`

```text
Usage: wa block [OPTIONS] CHAT

  Block a user.

Options:
  --help  Show this message and exit.
```

## `wa blocklist`

```text
Usage: wa blocklist [OPTIONS]

  List blocked users.

Options:
  --help  Show this message and exit.
```

## `wa chats`

```text
Usage: wa chats [OPTIONS]

  List chats, newest first, with their last message. Example: wa chats --type group

Options:
  --limit INTEGER              [default: 50]
  --type [user|group|channel]
  --unread-only
  --help                       Show this message and exit.
```

## `wa check`

```text
Usage: wa check [OPTIONS] NUMBERS...

  Check whether phone numbers use WhatsApp. Example: wa check 919876543210 14155550100

Options:
  --help  Show this message and exit.
```

## `wa contact`

```text
Usage: wa contact [OPTIONS] CHAT NAME PHONE

  Send a contact card. Example: wa contact me 'Ravi Kumar' 919876543210

Options:
  --help  Show this message and exit.
```

## `wa contacts`

```text
Usage: wa contacts [OPTIONS]

  Known contacts (saved names and push names). Example: wa contacts --query ravi

Options:
  --query TEXT
  --limit INTEGER  [default: 500]
  --help           Show this message and exit.
```

## `wa create-group`

```text
Usage: wa create-group [OPTIONS] NAME MEMBERS...

  Create a group. Example: wa create-group 'Trip' 919876543210 918888888888

Options:
  --help  Show this message and exit.
```

## `wa daemon`

```text
Usage: wa daemon [OPTIONS] COMMAND [ARGS]...

  Control the background WhatsApp daemon.

Options:
  --help  Show this message and exit.

Commands:
  restart  Stop and start the daemon.
  start    Start the daemon (no-op if running) and wait for the connection.
  stop     Stop the daemon.
```

## `wa daemon restart`

```text
Usage: wa daemon restart [OPTIONS]

  Stop and start the daemon.

Options:
  --help  Show this message and exit.
```

## `wa daemon start`

```text
Usage: wa daemon start [OPTIONS]

  Start the daemon (no-op if running) and wait for the connection.

Options:
  --help  Show this message and exit.
```

## `wa daemon stop`

```text
Usage: wa daemon stop [OPTIONS]

  Stop the daemon. New messages are not saved while it is stopped.

Options:
  --help  Show this message and exit.
```

## `wa delete`

```text
Usage: wa delete [OPTIONS] CHAT MESSAGE_IDS...

  Delete a message for everyone (your own, or any if you are group admin).

Options:
  --help  Show this message and exit.
```

## `wa download`

```text
Usage: wa download [OPTIONS] CHAT MESSAGE_IDS...

  Download the media of messages. Default folder: data/whatsapp/downloads/<chat>/. Example: wa
  download 919876543210 3EB0C431D5A3B2F

Options:
  --out TEXT  Folder to save into.
  --help      Show this message and exit.
```

## `wa download-all`

```text
Usage: wa download-all [OPTIONS] CHAT

  Download every stored media message of a chat. Example: wa download-all 'Family' --type image
  --since 2026-12-01

Options:
  --limit INTEGER                 How many recent media messages to look at.  [default: 100]
  --type [any|image|video|audio|voice|document|sticker|video_note]
                                  [default: any]
  --since TEXT
  --out TEXT
  --help                          Show this message and exit.
```

## `wa edit`

```text
Usage: wa edit [OPTIONS] CHAT MESSAGE_ID TEXT

  Edit one of your own sent messages (WhatsApp allows ~15 minutes).

Options:
  --help  Show this message and exit.
```

## `wa forward`

```text
Usage: wa forward [OPTIONS] CHAT MESSAGE_IDS...

  Forward stored messages (text or media) to another chat. Example: wa forward 919876543210
  3EB0C431D5A3B2F --to 'Family'

Options:
  --to TEXT  Destination chat.  [required]
  --help     Show this message and exit.
```

## `wa get`

```text
Usage: wa get [OPTIONS] MESSAGE_ID

  One stored message by its id. Example: wa get 3EB0C431D5A3B2F

Options:
  --chat TEXT  Chat the message is in (only needed if ids clash).
  --help       Show this message and exit.
```

## `wa group-info`

```text
Usage: wa group-info [OPTIONS] CHAT

  Group details with all participants. Example: wa group-info 'Family'

Options:
  --help  Show this message and exit.
```

## `wa groups`

```text
Usage: wa groups [OPTIONS]

  List groups you are in (asks WhatsApp, also refreshes names in the local store).

Options:
  --help  Show this message and exit.
```

## `wa history`

```text
Usage: wa history [OPTIONS] CHAT

  Ask the phone for older messages of a chat (they arrive in the background; the phone must be
  online). Run `wa messages CHAT` again after a few seconds.

Options:
  --count INTEGER  [default: 50]
  --help           Show this message and exit.
```

## `wa info`

```text
Usage: wa info [OPTIONS] CHAT

  A user's about text, lid and device count.

Options:
  --help  Show this message and exit.
```

## `wa invite-link`

```text
Usage: wa invite-link [OPTIONS] CHAT

  Get (or --revoke and renew) a group's invite link.

Options:
  --revoke
  --help    Show this message and exit.
```

## `wa join`

```text
Usage: wa join [OPTIONS] LINK

  Join a group with an invite link (https://chat.whatsapp.com/CODE or just CODE).

Options:
  --help  Show this message and exit.
```

## `wa leave`

```text
Usage: wa leave [OPTIONS] CHAT

  Leave a group.

Options:
  --help  Show this message and exit.
```

## `wa listen`

```text
Usage: wa listen [OPTIONS]

  Stream new messages and events as JSON lines until --timeout or Ctrl+C. Event types: message,
  edited, deleted, receipt, status, history_sync, pair_code, paired. Example: wa listen --only
  message --chat 919876543210 --timeout 300 --download

Options:
  --chat TEXT        Only events of this chat (repeatable).
  --only TEXT        Only these event types (repeatable).
  --incoming-only    Skip messages you sent.
  --timeout INTEGER  Stop after N seconds (0 = forever).  [default: 0]
  --download         Download media of new messages; adds 'path'.
  --out TEXT         Download folder.
  --help             Show this message and exit.
```

## `wa location`

```text
Usage: wa location [OPTIONS] CHAT LAT LON

  Send a location pin. Example: wa location me 19.0760 72.8777 --name Mumbai

Options:
  --name TEXT
  --address TEXT
  --help          Show this message and exit.
```

## `wa login`

```text
Usage: wa login [OPTIONS]

  Link this computer as a WhatsApp device with a pairing code. Prints the 8-character code; on the
  phone open WhatsApp > Linked devices > Link a device > Link with phone number instead, and type
  it. Example: wa login --phone 919876543210

Options:
  --phone TEXT    Your WhatsApp number with country code, digits only.  [required]
  --wait INTEGER  Seconds to wait for the link to finish (0 = return at once).  [default: 0]
  --help          Show this message and exit.
```

## `wa logout`

```text
Usage: wa logout [OPTIONS]

  Unlink this device from WhatsApp (you must log in again afterwards).

Options:
  --help  Show this message and exit.
```

## `wa members`

```text
Usage: wa members [OPTIONS] CHAT {add|remove|promote|demote} USERS...

  Add, remove, promote or demote group members. Example: wa members 'Trip' add 919876543210

Options:
  --help  Show this message and exit.
```

## `wa messages`

```text
Usage: wa messages [OPTIONS] CHAT

  Messages of one chat from the local store, oldest first. CHAT is a phone number (919876543210), a
  jid, 'me', or part of a contact/group name. Example: wa messages 919876543210 --limit 20 --since
  2026-12-01

Options:
  --limit INTEGER  [default: 50]
  --since TEXT     Only messages at/after this ISO date-time (UTC if no offset).
  --before TEXT    Only messages before this ISO date-time.
  --media-only
  --all-types      Also show reactions, poll votes and protocol messages.
  --help           Show this message and exit.
```

## `wa poll`

```text
Usage: wa poll [OPTIONS] CHAT QUESTION OPTIONS...

  Send a poll. Example: wa poll 'Family' 'Dinner?' Pizza Biryani --multiple

Options:
  --multiple  Allow choosing several options.
  --help      Show this message and exit.
```

## `wa profile-photo`

```text
Usage: wa profile-photo [OPTIONS] CHAT

  Download a user's or group's profile picture.

Options:
  --out TEXT
  --help      Show this message and exit.
```

## `wa react`

```text
Usage: wa react [OPTIONS] CHAT MESSAGE_ID EMOJI

  React to a message with an emoji; EMOJI 'none' removes your reaction.

Options:
  --help  Show this message and exit.
```

## `wa read`

```text
Usage: wa read [OPTIONS] CHAT

  Mark a chat's latest messages as read (sends blue ticks).

Options:
  --help  Show this message and exit.
```

## `wa reply`

```text
Usage: wa reply [OPTIONS] CHAT MESSAGE_ID TEXT

  Reply to (quote) a message. Example: wa reply 919876543210 3EB0C431D5A3B2F 'Yes, done'

Options:
  --help  Show this message and exit.
```

## `wa resolve`

```text
Usage: wa resolve [OPTIONS] CHAT

  Show which jid a name/number resolves to. CHAT is a phone number (919876543210), a jid, 'me', or
  part of a contact/group name.

Options:
  --help  Show this message and exit.
```

## `wa search`

```text
Usage: wa search [OPTIONS] QUERY

  Search message text in the local store. Example: wa search invoice --chat 'Accounts'

Options:
  --chat TEXT
  --limit INTEGER  [default: 50]
  --since TEXT
  --help           Show this message and exit.
```

## `wa send`

```text
Usage: wa send [OPTIONS] CHAT [TEXT]

  Send text and/or files. TEXT '-' reads stdin. With --file, TEXT becomes the caption of the first
  file. Kind (image/video/audio/document/sticker) comes from the file type unless --as. Examples: wa
  send 919876543210 'Hello' | wa send 'Family' --file photo.jpg 'Look!' | wa send me --file
  report.pdf

Options:
  --file TEXT                     File to send (repeat for several).
  --as [image|video|audio|document|sticker]
  --voice                         Send an audio file as a voice note (ogg/opus works best).
  --view-once
  --reply-to TEXT                 Message id to quote.
  --no-preview                    No link preview for URLs in text.
  --help                          Show this message and exit.
```

## `wa set-group`

```text
Usage: wa set-group [OPTIONS] CHAT

  Change a group's name, description (--topic) or photo.

Options:
  --name TEXT
  --topic TEXT
  --photo TEXT
  --help        Show this message and exit.
```

## `wa set-profile`

```text
Usage: wa set-profile [OPTIONS]

  Change your own WhatsApp name and/or profile photo.

Options:
  --name TEXT
  --photo TEXT  Path to a JPEG image.
  --help        Show this message and exit.
```

## `wa status`

```text
Usage: wa status [OPTIONS]

  Connection state, own number, and local store size. Starts the daemon if needed.

Options:
  --no-start  Only report; do not start the daemon.
  --help      Show this message and exit.
```

## `wa story`

```text
Usage: wa story [OPTIONS] COMMAND [ARGS]...

  WhatsApp stories (the Status tab): a photo, video or text your contacts see for 24 hours. For the
  'about' line on your profile use: wa about

Options:
  --help  Show this message and exit.

Commands:
  audience  Who will see a story: the phone's status privacy setting and the number of people.
  delete    Delete your own stories for everyone.
  list      Your own stories from the last 24 hours that were posted with wa or seen by it.
  post      Post a story.
```

## `wa story audience`

```text
Usage: wa story audience [OPTIONS]

  Who will see a story: the phone's status privacy setting and the number of people.

Options:
  --help  Show this message and exit.
```

## `wa story delete`

```text
Usage: wa story delete [OPTIONS] STORY_IDS...

  Delete your own stories for everyone. Example: wa story delete 3EB0C431D5A3B2F

Options:
  --help  Show this message and exit.
```

## `wa story list`

```text
Usage: wa story list [OPTIONS]

  Your own stories from the last 24 hours that were posted with wa or seen by it.

Options:
  --help  Show this message and exit.
```

## `wa story post`

```text
Usage: wa story post [OPTIONS] [TEXT]

  Post a story. Real people see it: check 'wa story audience' first. With --file, TEXT is the
  caption. TEXT '-' reads stdin. Example: wa story post 'Good morning' --file photo.jpg

Options:
  --file TEXT  Photo or video.
  --help       Show this message and exit.
```

## `wa typing`

```text
Usage: wa typing [OPTIONS] CHAT

  Show 'typing…' or 'recording audio…' in a chat (or stop it with paused).

Options:
  --state [typing|recording|paused]
                                  [default: typing]
  --help                          Show this message and exit.
```

## `wa unblock`

```text
Usage: wa unblock [OPTIONS] CHAT

  Unblock a user.

Options:
  --help  Show this message and exit.
```

## `wa unread`

```text
Usage: wa unread [OPTIONS]

  Chats with unread messages and their latest messages.

Options:
  --limit INTEGER     Max chats.  [default: 20]
  --per-chat INTEGER  [default: 20]
  --help              Show this message and exit.
```
