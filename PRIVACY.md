# Privacy policy

Last updated: 25 December 2026

msgcli is free, open-source software that you run on your own computer (or on your own server). It gives you, and the
AI agents you choose, command-line access to your own WhatsApp, Telegram, Gmail and Google Drive accounts.

## What the developer collects

Nothing. msgcli has no analytics, no advertising and no developer-run server. Your messages, emails, files and
sign-ins are never sent to the developer.

## What msgcli accesses

Only the accounts you connect, and only to carry out the commands that you or your agent run. For Google Drive this
means listing, reading, downloading, uploading, changing, moving to the trash and sharing files. `drive ocr` uploads
page pictures to your own Drive as temporary files, reads their text and deletes them again. The one thing that
runs in the background is saving WhatsApp messages (and Telegram messages, if you start the archive) on your machine.

## Where data is kept

- Sign-ins, saved messages and downloads are stored on your own machine, in the project folder (`.env`, `*.session`
  and `data/`). The Google Drive sign-in is in `data/drive/token.json`.
- If you set up your own server, that data is stored there too, and travels between your machines over SSH.

## Who receives data

- WhatsApp, Telegram and Google, because msgcli talks to them directly to do what you ask.
- People you send messages to or share files with.
- **Your AI agent.** If you let an AI agent use msgcli, whatever it reads is handled by that agent and may be sent to
  the company that provides it. Their privacy policy applies to that. Choose an agent you trust.

msgcli does not sell your data or pass it to anyone else.

## Removing your data

- Delete the project folder, including `data/`, `.env` and any `*.session` file.
- Google: remove the app at https://myaccount.google.com/connections, and delete any app password you made for it.
- WhatsApp: Linked devices on your phone. Telegram: Settings > Devices.

## Questions

Open an issue at https://github.com/AbhishekSRaut/msgcli/issues. Issues are public, so don't put private data in them.
Changes to this policy appear in this file, and its history is on GitHub.
