"""Run `wa`/`tg` on the server over SSH when MSGCLI_REMOTE is set (the PC side of the deployment).

- Files given with --file/--photo are uploaded to a per-call temp folder on the server first.
- Download commands write into that temp folder on the server; every file is copied back to the PC
  (--out, or data/<service>/downloads) and the paths in the JSON are rewritten to the PC paths.
- The temp folder is always deleted afterwards, so nothing piles up on the server.
Output (JSON, or JSON lines for listen) passes through unchanged otherwise.
"""
from __future__ import annotations

import json
import shlex
import subprocess
import sys
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

from msgcli.core.output import to_json
from msgcli.core.paths import downloads_dir, env

FILE_OPTIONS = ("--file", "--photo")
DOWNLOAD_COMMANDS = ("download", "download-all", "profile-photo")
SERVICE = {"wa": "whatsapp", "tg": "telegram"}
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=30"]


def remote_host() -> str | None:
    return env("MSGCLI_REMOTE")


def _command_name(args: list[str]) -> str | None:
    return next((a for a in args if not a.startswith("-")), None)


def _option_value(args: list[str], name: str) -> str | None:
    for i, arg in enumerate(args):
        if arg == name and i + 1 < len(args):
            return args[i + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    return None


def _without_option(args: list[str], name: str) -> list[str]:
    out, skip = [], False
    for i, arg in enumerate(args):
        if skip:
            skip = False
            continue
        if arg == name and i + 1 < len(args):
            skip = True
            continue
        if not arg.startswith(name + "="):
            out.append(arg)
    return out


class Forwarder:
    def __init__(self, host: str, prog: str, args: list[str]):
        self.host, self.prog, self.args = host, prog, list(args)
        self.root = PurePosixPath(env("MSGCLI_REMOTE_DIR") or "/opt/msgcli")
        self.tmp = self.root / "data" / "tmp" / uuid.uuid4().hex
        self.uses_tmp = False
        self.local_out: Path | None = None

    def _ssh(self, command: str, **kwargs: Any) -> subprocess.CompletedProcess:
        return subprocess.run(["ssh", *SSH_OPTS, self.host, command], **kwargs)

    def _start_tmp(self) -> None:
        """Create this call's temp folder; also remove ones left by calls killed over 12 hours ago."""
        if self.uses_tmp:
            return
        base = shlex.quote(str(self.tmp.parent))
        self._ssh(f"mkdir -p {shlex.quote(str(self.tmp))} && find {base} -mindepth 1 -maxdepth 1 -mmin +720 "
                  "-exec rm -rf {} +", check=True)
        self.uses_tmp = True

    def _upload_files(self) -> None:
        up = self.tmp / "up"
        for i, arg in enumerate(list(self.args)):
            for opt in FILE_OPTIONS:
                local = None
                if arg == opt and i + 1 < len(self.args):
                    local, index, prefix = self.args[i + 1], i + 1, ""
                elif arg.startswith(opt + "="):
                    local, index, prefix = arg.split("=", 1)[1], i, opt + "="
                if local is None:
                    continue
                path = Path(local).expanduser()
                if not path.is_file():
                    continue  # let the server report file_not_found
                self._start_tmp()
                folder = up / str(i)  # one folder per file keeps the real file name
                self._ssh(f"mkdir -p {shlex.quote(str(folder))}", check=True)
                target = folder / path.name
                with path.open("rb") as handle:
                    self._ssh(f"cat > {shlex.quote(str(target))}", stdin=handle, check=True)
                self.args[index] = prefix + str(target)

    def _prepare_download(self) -> None:
        name = _command_name(self.args)
        if name not in DOWNLOAD_COMMANDS and not (name == "listen" and "--download" in self.args):
            return
        self.local_out = Path(_option_value(self.args, "--out") or downloads_dir(SERVICE[self.prog]))
        self.args = _without_option(self.args, "--out") + ["--out", str(self.tmp / "dl")]
        self._start_tmp()

    def _fetch(self, value: Any) -> Any:
        """Copy back every server path under the temp download folder; return the PC paths."""
        if isinstance(value, dict):
            return {k: self._fetch(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._fetch(v) for v in value]
        prefix = str(self.tmp / "dl") + "/"
        if isinstance(value, str) and value.startswith(prefix) and self.local_out is not None:
            local = self.local_out / value[len(prefix):]
            local.parent.mkdir(parents=True, exist_ok=True)
            with local.open("wb") as handle:
                self._ssh(f"cat {shlex.quote(value)}", stdout=handle, check=True)
            return str(local)
        return value

    def run(self) -> int:
        try:
            self._upload_files()
            self._prepare_download()
            remote_cmd = " ".join(shlex.quote(p) for p in [str(self.root / ".venv" / "bin" / self.prog),
                                                            *self.args])
            needs_stdin = "-" in self.args
            proc = subprocess.Popen(["ssh", *SSH_OPTS, self.host, remote_cmd], stdout=subprocess.PIPE,
                                    stdin=None if needs_stdin else subprocess.DEVNULL)
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                if self.local_out is not None and str(self.tmp) in line:
                    try:
                        line = to_json(self._fetch(json.loads(line)))
                    except (ValueError, subprocess.CalledProcessError):
                        pass
                print(line, flush=True)
            code = proc.wait()
        except KeyboardInterrupt:
            code = 130
        except subprocess.CalledProcessError as exc:
            print(to_json({"ok": False, "error": {"code": "remote_transfer_failed", "message": str(exc)}}))
            code = 1
        finally:
            if self.uses_tmp:
                self._ssh(f"rm -rf {shlex.quote(str(self.tmp))}", stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL)
        if code == 255:
            print(to_json({"ok": False, "error": {"code": "remote_unreachable",
                                                  "message": f"ssh to {self.host} failed"}}))
            return 1
        return code


def forward_if_remote(prog: str) -> None:
    """Call first thing in main(): when MSGCLI_REMOTE is set, run on the server and exit."""
    host = remote_host()
    if host:
        sys.exit(Forwarder(host, prog, sys.argv[1:]).run())
