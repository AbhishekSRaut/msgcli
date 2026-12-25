# Architecture

```
src/msgcli/
  app.py                 `msgcli` umbrella (msgcli wa ..., msgcli tg ...)
  core/                  shared by both services
    output.py            the JSON contract (json_command decorator, emit_line for streams)
    errors.py            CliError(code, message)
    paths.py             data folders, .env loading
    files.py             safe file names, media kind from file type
    dates.py             ISO dates for --since/--schedule
    text_input.py        "-" = read message text from stdin
  telegram/              tg: one short Telethon connection per command
    app.py               root group; registers cmd_* modules
    connection.py        session lock + connect/disconnect; in-memory copy for listen
    peers.py             name/username/id/link -> entity
    serialize.py         Telethon objects -> dicts
    cmd_account.py  cmd_chats.py  cmd_messages.py  cmd_send.py  cmd_media.py  cmd_groups.py  cmd_stream.py
  drive/                 drive: Google Drive REST API v3, one short run per command
    connection.py        browser sign-in, saved token (data/drive/token.json), one checked request function
    items.py             id/link/name -> one file; search; file -> dict
    transfer.py          one file -> Drive in pieces, with retry and resume (state in data/drive/uploads)
    ocr.py               picture -> temporary Google Doc -> text -> Doc deleted
    pdf_text.py          PDF pages; decides whether a page's hidden text layer can be trusted or needs OCR
    columns.py           cuts a page picture into its columns
    cmd_account.py  cmd_read.py  cmd_upload.py  cmd_manage.py  cmd_share.py  cmd_ocr.py
  whatsapp/              wa: CLI <-> localhost RPC <-> daemon <-> neonize
    app.py               root group; registers cmd_* modules
    cmd_*.py             CLI side: parse options, call rpc_client.call(method, params)
    rpc_client.py        find/start the daemon, POST /rpc with the token
    daemon_main.py       daemon process entry (python -m msgcli.whatsapp.daemon_main)
    daemon.py            neonize client, event handlers, event log for listen
    rpc_server.py        localhost HTTP server, dispatches to methods_*.METHODS
    methods_*.py         daemon side: one function per RPC method
    targets.py           CHAT text -> JID, message id -> stored event
    store.py             SQLite: messages (with raw proto for reply/download), chats, contacts
    history.py           history-sync protos -> store
    content.py           message body -> type/text/media
    jids.py              JID parsing/printing
```

## Deployment shape (optional server)

PC `wa ...` -> `core/remote.py` (MSGCLI_REMOTE set) -> `ssh <server> /opt/msgcli/.venv/bin/wa ...` -> the
same code on the server. Services there: `msgcli-wa` (daemon) and `msgcli-tg-archive` (`tg archiver run`, its own
copy of the session in `data/telegram/archiver.session` for update state). `tg` send/edit/delete record into the
archive themselves (`archive_store.record_sent`), because Telegram never echoes them to the archiver, which uses
the same login. Details: [DEPLOY.md](DEPLOY.md).

## WhatsApp flow

```
wa send 9198... "hi"
  -> cmd_send.send -> rpc_client.call("send_text", {...})
       (starts the daemon if data/whatsapp/daemon.json is missing or stale)
  -> POST http://127.0.0.1:<port>/rpc  X-Token: <token>
  -> rpc_server -> methods_send.send_text(daemon, chat, text)
  -> targets.chat() -> neonize client.send_message() -> store saves our own message
  <- {"ok": true, "data": {message}}
```

Incoming messages: neonize `MessageEv` -> `Daemon._on_message` -> `store.save_message` (keeps the
raw event bytes, so `reply`, `react`, `forward` and `download` work on any stored message) ->
event log -> `wa listen` long-polls `events`.

Edits and deletes from others arrive as protocol messages; they update the stored row
(`text` / `deleted`) and are published as `edited` / `deleted` events.

## Data folder (`data/`, git-ignored)

```
data/telegram/session.lock          cross-process lock for tg
data/telegram/downloads/<chat>/     tg downloads
data/telegram/login_pending.json    phone_code_hash between the two login steps
data/drive/token.json               Google Drive sign-in
data/whatsapp/session.sqlite3       whatsmeow device keys (the WhatsApp login)
data/whatsapp/messages.sqlite3      local message store
data/whatsapp/daemon.json           pid, port, token of the running daemon
data/whatsapp/daemon.log|out        daemon logs
data/whatsapp/downloads/<chat>/     wa downloads
```

## Adding a command

- **tg**: add a click command in the right `cmd_*.py` (or a new module registered in `app.py`).
  Use `@json_command`, `connection.run(body)`, `peers.resolve`, `serialize.*`.
- **wa**: add the daemon function to a `methods_*.py` and its `METHODS` dict, then the click command
  in a `cmd_*.py` calling `call("<name>", {...})`.
- Then: add tests, run `scripts/gen_command_docs.py`, run the gate.

## Contact names (WhatsApp)

Name order: the name saved in the owner's phone book, then the chat name, then the person's own profile
("~name") push name. Saved names come from WhatsApp app-state sync, which whatsmeow keeps in
`session.sqlite3` (`whatsmeow_contacts`); `whatsapp/saved_names.py` copies them into the message store on
connect and 20 s after each burst of app-state changes, so a rename on the phone shows up by itself.
