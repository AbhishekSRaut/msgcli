"""setup_email.py only adds/replaces the two Gmail keys and keeps every other .env line."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _module(tmp_path: Path):
    spec = importlib.util.spec_from_file_location("setup_email", ROOT / "scripts" / "setup_email.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    module.ROOT = tmp_path
    module.ENV = tmp_path / ".env"
    return module


def test_save_keeps_other_keys_and_replaces_old_gmail(tmp_path: Path) -> None:
    mod = _module(tmp_path)
    mod.ENV.write_text("TG_API_ID=1\nTG_API_HASH=abc\nGMAIL_ADDRESS=old@gmail.com\nMSGCLI_REMOTE=x\n", encoding="utf-8")
    mod.save("new@gmail.com", "abcdabcdabcdabcd")
    text = mod.ENV.read_text(encoding="utf-8")
    for line in ("TG_API_ID=1", "TG_API_HASH=abc", "MSGCLI_REMOTE=x", "GMAIL_ADDRESS=new@gmail.com",
                 "GMAIL_APP_PASSWORD=abcdabcdabcdabcd"):
        assert line in text.splitlines()
    assert "old@gmail.com" not in text
    assert len(list((tmp_path / "data" / "env-backups").iterdir())) == 1
    mod.save("new@gmail.com", "zzzzzzzzzzzzzzzz")  # running twice does not duplicate
    assert mod.ENV.read_text(encoding="utf-8").count("GMAIL_ADDRESS=") == 1
    assert mod.ENV.read_text(encoding="utf-8").count("# Gmail for the mail command") == 1


def test_password_prompt_strips_spaces(tmp_path: Path, monkeypatch) -> None:
    mod = _module(tmp_path)
    monkeypatch.setattr(mod.getpass, "getpass", lambda prompt: "abcd efgh ijkl mnop")
    assert mod.ask_password() == "abcdefghijklmnop"
