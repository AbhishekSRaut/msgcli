"""Google sign-in for Drive: the saved token, the browser login, and one checked API request function.

The Google libraries are imported inside functions, so the other tools work where they are not installed.
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path
from typing import Any

from msgcli.core.errors import CliError
from msgcli.core.files import existing_file
from msgcli.core.paths import service_dir

API = "https://www.googleapis.com/drive/v3"
UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"
FULL_SCOPE = "https://www.googleapis.com/auth/drive"
TIMEOUT = 60
LOGIN_HINT = "The owner must sign in: drive login --client <client_secret.json>"


def token_path() -> Path:
    return service_dir("drive") / "token.json"


def _save(creds: Any) -> None:
    """Write the token in one step, so a parallel call never reads half a file."""
    target = token_path()
    temp = target.with_name(f"token.{os.getpid()}.tmp")
    try:
        temp.write_text(creds.to_json(), encoding="utf-8")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def credentials() -> Any:
    """The saved sign-in, refreshed when its short-lived access token has run out."""
    from google.auth.exceptions import RefreshError, TransportError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if not token_path().is_file():
        raise CliError("drive_not_logged_in", f"Google Drive is not signed in. {LOGIN_HINT}")
    try:
        creds = Credentials.from_authorized_user_file(str(token_path()))
    except ValueError as exc:
        raise CliError("drive_not_logged_in", f"The saved Drive sign-in is not usable. {LOGIN_HINT}") from exc
    if not creds.valid:
        try:
            creds.refresh(Request())
        except TransportError as exc:
            raise CliError("network_error", "Could not reach Google to refresh the sign-in.") from exc
        except RefreshError as exc:
            raise CliError("drive_login_expired", f"The Drive sign-in expired or was removed. {LOGIN_HINT}") from exc
        with contextlib.suppress(PermissionError):  # Windows: a parallel call is using the file; ours still works
            _save(creds)
    return creds


def has_full_access(creds: Any) -> bool:
    return FULL_SCOPE in (creds.scopes or [])


def login(client_file: str, timeout: int) -> Any:
    """Open the browser for Google's consent page, wait for the answer, and save the sign-in."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    try:
        flow = InstalledAppFlow.from_client_secrets_file(str(existing_file(client_file)), [FULL_SCOPE])
    except ValueError as exc:
        raise CliError("bad_client_file", "That is not a Google OAuth client file (Desktop app type).") from exc
    try:
        with contextlib.redirect_stdout(sys.stderr):  # stdout carries only our JSON
            creds = flow.run_local_server(
                port=0, timeout_seconds=timeout, prompt="consent", access_type="offline",
                success_message="Google Drive is connected to msgcli. You can close this tab.")
    except CliError:
        raise
    except (Exception, Warning) as exc:  # noqa: BLE001 - denied, timed out, or the access box was left unticked
        raise CliError("drive_login_failed", f"Sign-in was not completed ({type(exc).__name__}). "
                                             "Run drive login again.") from exc
    _save(creds)
    return creds


def _error(response: Any) -> CliError:
    try:
        error = response.json()["error"]
        message = error.get("message", "")
        reason = (error.get("errors") or [{}])[0].get("reason", "")
    except (ValueError, KeyError, TypeError, AttributeError):
        message, reason = response.text[:300], ""
    code = {404: "drive_file_not_found", 401: "drive_login_expired", 429: "rate_limited"}.get(response.status_code)
    if code is None and response.status_code == 403:
        code = "rate_limited" if "ateLimit" in reason else "drive_no_permission"
    if response.status_code >= 500:
        code = "drive_unavailable"
    return CliError(code or "drive_error", f"{message} ({response.status_code} {reason})".replace(" )", ")"))


def request(method: str, url: str, **kwargs: Any) -> Any:
    """One authorised call. url is an API path ("/files") or a full address. Raises CliError on failure."""
    import requests

    if url.startswith("/"):
        url = API + url
        kwargs["params"] = {"supportsAllDrives": "true", **(kwargs.get("params") or {})}
    headers = {**(kwargs.pop("headers", None) or {}), "Authorization": f"Bearer {credentials().token}"}
    try:
        response = requests.request(method, url, headers=headers, timeout=TIMEOUT, **kwargs)
    except requests.RequestException as exc:
        raise CliError("network_error", f"Could not reach Google Drive ({type(exc).__name__}).") from exc
    if not response.ok:
        raise _error(response)
    return response
