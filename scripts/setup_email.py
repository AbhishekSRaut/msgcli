"""Ask for the Gmail address and app password, test them, and save them into .env.

Run:  .venv\\Scripts\\python scripts\\setup_email.py

- Only GMAIL_ADDRESS and GMAIL_APP_PASSWORD are added or replaced; every other line of .env stays as it is.
- The password is typed hidden and never printed.
- The old .env is backed up to data/env-backups/ first (git-ignored).
"""
from __future__ import annotations

import datetime as dt
import getpass
import imaplib
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
KEYS = ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def ask_address() -> str:
    while True:
        value = input("Gmail address: ").strip()
        if EMAIL_RE.match(value):
            return value
        print("That does not look like an email address. Try again.")


def ask_password() -> str:
    print("App password: 16 letters from Google Account > Security > App passwords. Spaces are fine.")
    while True:
        value = re.sub(r"\s+", "", getpass.getpass("App password (typing is hidden): "))
        if re.fullmatch(r"[A-Za-z]{16}", value):
            return value
        print("An app password is exactly 16 letters. Try again.")


def check_login(address: str, password: str) -> bool:
    try:
        with imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30) as imap:
            imap.login(address, password)
            imap.logout()
        return True
    except imaplib.IMAP4.error:
        return False
    except OSError as exc:
        print(f"Could not reach Gmail ({exc}). Saving anyway; check your connection later with: mail status")
        return True


def save(address: str, password: str) -> None:
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    if ENV.exists():
        backups = ROOT / "data" / "env-backups"
        backups.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ENV, backups / f".env.{dt.datetime.now():%Y%m%d-%H%M%S}")
    kept = [line for line in lines if not any(line.startswith(k + "=") for k in KEYS)]
    if not any(line.strip() == "# Gmail for the mail command (set by scripts/setup_email.py)" for line in kept):
        kept += ["", "# Gmail for the mail command (set by scripts/setup_email.py)"]
    kept += [f"GMAIL_ADDRESS={address}", f"GMAIL_APP_PASSWORD={password}"]
    tmp = ENV.with_name(".env.tmp")
    tmp.write_text("\n".join(kept) + "\n", encoding="utf-8")
    os.replace(tmp, ENV)


def main() -> int:
    print("Set up Gmail for the mail command.")
    address = ask_address()
    password = ask_password()
    print("Checking the login with Gmail...")
    if not check_login(address, password):
        print("Gmail refused this address and app password. Nothing was saved. Check them and run this again.")
        return 1
    save(address, password)
    print(f"Saved to {ENV}. Test it with: .venv\\Scripts\\mail.exe status")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled. Nothing was saved.")
        sys.exit(1)
