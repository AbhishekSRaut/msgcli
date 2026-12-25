# Running msgcli on a server (optional)

You don't need this to use msgcli. A server keeps WhatsApp connected and the Telegram archive running while your PC is
off. Your PC can then run `wa` and `tg` on the server over SSH, with the same commands.

```
PC:  wa send me "hi"  --ssh-->  server: /opt/msgcli/.venv/bin/wa send me "hi"  -->  WhatsApp
```

Files you send are uploaded for the call, downloads are copied back to the PC, and the temp copies are deleted.
`mail` and `drive` keep nothing running, so they always run where you call it.

## 1. Install on the server

For Ubuntu/Debian with Python 3.11+ and a user called `ubuntu`. If yours differs, change `User`, `Group` and the paths
in `deploy/*.service`.

```bash
sudo apt install -y git ffmpeg python3-venv
sudo install -d -o ubuntu -g ubuntu -m 700 /opt/msgcli
git clone https://github.com/AbhishekSRaut/msgcli /opt/msgcli
cd /opt/msgcli
python3 -m venv .venv
.venv/bin/pip install -e .
cp .env.example .env
chmod 600 .env
```

In the server's `.env` set `TG_API_ID`, `TG_API_HASH` and `MSGCLI_MANAGED=1` (systemd owns the WhatsApp daemon).

## 2. Log in on the server

Log in fresh there. **Never use one session file in two places**: Telegram can revoke it and WhatsApp can unlink it.

- **Telegram:** `.venv/bin/tg login --phone +<number>`, then the same with `--code <code>`.
- **WhatsApp:** add `MSGCLI_PAIR_PHONE=<number with country code>` to `.env`, start the service (step 3), read
  `pair_code` from `.venv/bin/wa status`, and type it on your phone. Then remove that line from `.env`.

## 3. Start the services

```bash
sudo cp deploy/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now msgcli-wa msgcli-tg-archive
```

| Service | What it does |
|---|---|
| `msgcli-wa` | WhatsApp daemon; saves every message to `data/whatsapp/messages.sqlite3` |
| `msgcli-tg-archive` | Saves every Telegram message (text and media info, no files) to `data/telegram/archive.sqlite3` |

The unit files set CPU and memory limits so msgcli stays small next to other services. Logs rotate in `data/`.

## 4. Point your PC at it

SSH must work with a key, without asking for a password. In the PC's `.env`:

```
MSGCLI_REMOTE=myserver
```

`myserver` is a host from your `~/.ssh/config`, or `user@address`. If you didn't use `/opt/msgcli`, also set
`MSGCLI_REMOTE_DIR`. Check with `wa status` and `tg status`.

## Updating

```bash
cd /opt/msgcli && git pull && .venv/bin/pip install -e .
sudo systemctl restart msgcli-wa msgcli-tg-archive
```

## Security

The server now holds sessions that can read and send as you, and a copy of your messages. Use SSH keys only, keep the
system updated, keep `/opt/msgcli` private (mode 700), and don't put it on a machine you share. If the server is ever
compromised, remove its login on your phone: WhatsApp > Linked devices, and Telegram > Settings > Devices.
