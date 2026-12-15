"""Strava OAuth2 authentication, token refresh, and 0600 credential storage.

Credentials and OAuth tokens are stored in ``credentials.json`` alongside
``config.ini`` with owner-only permissions (0600 on POSIX) so ``config.ini``
remains safe to inspect via ``--config`` or share.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import getpass
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import sys
import time
from typing import TYPE_CHECKING, Any, Callable
from urllib.parse import parse_qs, urlparse
import webbrowser

import requests
import stravalib
from stravalib import exc as strava_exc

from ..utils.colors import Colors

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig

CREDENTIALS_FILENAME = "credentials.json"
# 'activity:read_all' includes private activities; 'profile:read_all' is required
# by Strava's GET /athlete endpoint to return bikes and shoes.
STRAVA_OAUTH_SCOPES = ["read", "activity:read_all", "profile:read_all"]
TOKEN_EXPIRY_BUFFER_SECONDS = 300
OAUTH_CALLBACK_TIMEOUT_SECONDS = 180.0
STRAVA_API_SETTINGS_URL = "https://www.strava.com/settings/api"


class StravaAuthError(Exception):
    """Raised when Strava authentication or credential loading fails."""


@dataclass
class StravaCredentials:
    """Persisted Strava OAuth2 application credentials and active tokens."""

    client_id: int
    client_secret: str
    access_token: str
    refresh_token: str
    expires_at: int

    def is_expired(self, now: float | None = None) -> bool:
        """Return True if the access token is expired or within the refresh buffer."""
        current_time = time.time() if now is None else now
        return self.expires_at <= int(current_time) + TOKEN_EXPIRY_BUFFER_SECONDS


def credentials_path_for_config(config: StravaConfig) -> Path:
    """Return the credentials.json path located alongside config.ini."""
    return Path(config.config_dir) / CREDENTIALS_FILENAME


def load_credentials(path: Path) -> StravaCredentials | None:
    """Load saved credentials from disk, or return None if the file does not exist."""
    if not path.exists():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return StravaCredentials(
            client_id=int(data["client_id"]),
            client_secret=str(data["client_secret"]),
            access_token=str(data["access_token"]),
            refresh_token=str(data["refresh_token"]),
            expires_at=int(data["expires_at"]),
        )
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise StravaAuthError(
            f"Failed to read Strava credentials from '{path}': {e}. "
            f"Delete the file and re-run --sync to re-authenticate."
        ) from e


def save_credentials(path: Path, creds: StravaCredentials) -> None:
    """Persist credentials to disk with owner-only (0600) permissions."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(asdict(creds), indent=2) + "\n"

    if os.name == "posix":
        # Open with 0600 from creation so secrets are never briefly world-readable.
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
        except Exception:
            os.close(fd)
            raise
        os.chmod(path, 0o600)
    else:
        path.write_text(payload, encoding="utf-8")


def extract_code_from_input(raw_input: str) -> str:
    """Extract an OAuth authorization code from either a pasted redirect URL or bare code."""
    text = raw_input.strip()
    if not text:
        raise StravaAuthError("No authorization code provided.")

    if "://" in text or "code=" in text:
        parsed = urlparse(text)
        query = parse_qs(parsed.query)
        if not query and "code=" in text:
            query = parse_qs(text)
        if "error" in query:
            raise StravaAuthError(f"Strava authorization was denied: {query['error'][0]}")
        codes = query.get("code")
        if codes and codes[0].strip():
            return codes[0].strip()
        raise StravaAuthError("Could not find a 'code' parameter in the pasted URL.")

    return text


def _create_stravalib_client(
    *,
    access_token: str | None = None,
    refresh_token: str | None = None,
    token_expires: int | None = None,
) -> stravalib.Client:
    """Instantiate a stravalib Client configured for explicit token & rate-limit handling."""
    # We manage token refresh via credentials.json rather than env vars, so suppress
    # stravalib's noisy startup warning about missing STRAVA_CLIENT_ID env vars.
    os.environ.setdefault("SILENCE_TOKEN_WARNINGS", "true")
    # Disable stravalib's auto-sleeping limiter so HTTP 429 raises RateLimitExceeded
    # immediately and our sync loop can save progress and exit cleanly.
    return stravalib.Client(
        access_token=access_token,
        refresh_token=refresh_token,
        token_expires=token_expires,
        rate_limit_requests=False,
    )


def _prompt_client_credentials() -> tuple[int, str]:
    """Read client_id and client_secret from environment variables or interactive prompts."""
    env_id = os.environ.get("STRAVA_CLIENT_ID", "").strip()
    env_secret = os.environ.get("STRAVA_CLIENT_SECRET", "").strip()

    if env_id and env_secret:
        try:
            return int(env_id), env_secret
        except ValueError as e:
            raise StravaAuthError(f"STRAVA_CLIENT_ID must be an integer, got '{env_id}'.") from e

    print(f"{Colors.HEADER}{Colors.BOLD}=== STRAVA FIRST-TIME SETUP ==={Colors.ENDC}")
    print("To sync your activities, create a free personal Strava API application:")
    print(f"  1. Open {Colors.OKBLUE}{STRAVA_API_SETTINGS_URL}{Colors.ENDC}")
    print("  2. Set 'Authorization Callback Domain' to: localhost")
    print("  3. Copy your Client ID and Client Secret below.")
    print()

    raw_id = env_id or input("Strava Client ID: ").strip()
    try:
        client_id = int(raw_id)
    except ValueError as e:
        raise StravaAuthError(f"Invalid Strava Client ID '{raw_id}': must be an integer.") from e

    client_secret = env_secret or getpass.getpass("Strava Client Secret (input hidden): ").strip()
    if not client_secret:
        raise StravaAuthError("Strava Client Secret cannot be empty.")

    return client_id, client_secret


def _capture_oauth_code_via_localhost(
    auth_url: str,
    server: HTTPServer,
    expected_state: str,
    timeout: float = OAUTH_CALLBACK_TIMEOUT_SECONDS,
) -> str | None:
    """Wait for Strava's redirect on the local callback server.

    Returns the authorization code on success, or None if the server times out or
    the user interrupts (allowing fallback to manual paste).
    """
    captured: dict[str, str | None] = {"code": None, "error": None}

    class _CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler naming)
            parsed = urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return

            params = parse_qs(parsed.query)
            if "error" in params:
                captured["error"] = params["error"][0]
                body = "<h1>Authorization denied</h1><p>You may close this tab.</p>"
                self._send_html(400, body)
                return

            state_values = params.get("state")
            if not state_values or state_values[0] != expected_state:
                captured["error"] = "OAuth state mismatch"
                body = "<h1>Authorization failed</h1><p>State mismatch. Please retry.</p>"
                self._send_html(400, body)
                return

            codes = params.get("code")
            if not codes or not codes[0]:
                captured["error"] = "Missing authorization code"
                body = "<h1>Authorization failed</h1><p>Missing code parameter.</p>"
                self._send_html(400, body)
                return

            captured["code"] = codes[0]
            body = (
                "<h1>Strava authorization complete</h1>"
                "<p>You can close this tab and return to your terminal.</p>"
            )
            self._send_html(200, body)

        def _send_html(self, status: int, body: str) -> None:
            encoded = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format: str, *args: Any) -> None:
            # Silence default stderr HTTP access logs so terminal output stays clean.
            return

    server.RequestHandlerClass = _CallbackHandler
    server.timeout = 1.0

    print(f"Opening Strava authorization page in your browser...")
    print(f"If it does not open automatically, visit:\n  {Colors.OKBLUE}{auth_url}{Colors.ENDC}")
    print("Waiting for browser callback (press Ctrl+C to enter the code manually)...")

    opened = webbrowser.open(auth_url)
    if not opened:
        return None

    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline and captured["code"] is None and captured["error"] is None:
            server.handle_request()
    except KeyboardInterrupt:
        print()
        return None

    if captured["error"]:
        raise StravaAuthError(f"Strava authorization failed: {captured['error']}")

    return captured["code"]


def run_interactive_oauth(
    creds_path: Path,
    *,
    client_factory: Callable[..., Any] = _create_stravalib_client,
) -> StravaCredentials:
    """Guide the user through Strava OAuth2 authorization and persist credentials."""
    client_id, client_secret = _prompt_client_credentials()
    state = secrets.token_urlsafe(16)
    client = client_factory()

    # Bind an ephemeral localhost port (Strava validates only the 'localhost' domain).
    server: HTTPServer | None = None
    try:
        server = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        port = server.server_address[1]
    except OSError:
        server = None
        port = 8000

    redirect_uri = f"http://localhost:{port}/callback"
    auth_url = client.authorization_url(
        client_id=client_id,
        redirect_uri=redirect_uri,
        scope=STRAVA_OAUTH_SCOPES,
        state=state,
    )

    code: str | None = None
    try:
        if server is not None:
            code = _capture_oauth_code_via_localhost(auth_url, server, state)
    finally:
        if server is not None:
            server.server_close()

    if code is None:
        print()
        print("Manual authorization fallback:")
        print(f"  1. Open this URL in any browser:\n     {Colors.OKBLUE}{auth_url}{Colors.ENDC}")
        print("  2. Authorize the app. Your browser will redirect to http://localhost:.../callback?...")
        print("  3. Paste the full redirected URL (or just the 'code' value) below.")
        raw_input = input("Redirected URL or code: ")
        code = extract_code_from_input(raw_input)

    try:
        token_info = client.exchange_code_for_token(
            client_id=client_id,
            client_secret=client_secret,
            code=code,
        )
    except (strava_exc.Fault, requests.RequestException) as e:
        raise StravaAuthError(f"Failed to exchange Strava authorization code for token: {e}") from e

    creds = StravaCredentials(
        client_id=client_id,
        client_secret=client_secret,
        access_token=str(token_info["access_token"]),
        refresh_token=str(token_info["refresh_token"]),
        expires_at=int(token_info["expires_at"]),
    )
    save_credentials(creds_path, creds)
    print(f"{Colors.OKGREEN}Strava authentication successful. Credentials saved to: {creds_path}{Colors.ENDC}")
    return creds


def refresh_credentials(
    creds: StravaCredentials,
    creds_path: Path,
    *,
    client_factory: Callable[..., Any] = _create_stravalib_client,
) -> StravaCredentials:
    """Refresh an expired access token using the saved refresh_token and persist it."""
    client = client_factory()
    try:
        refreshed = client.refresh_access_token(
            client_id=creds.client_id,
            client_secret=creds.client_secret,
            refresh_token=creds.refresh_token,
        )
    except (strava_exc.Fault, requests.RequestException) as e:
        raise StravaAuthError(
            f"Failed to refresh Strava access token: {e}. "
            f"If your authorization was revoked, delete '{creds_path}' and re-run --sync."
        ) from e

    updated = StravaCredentials(
        client_id=creds.client_id,
        client_secret=creds.client_secret,
        access_token=str(refreshed["access_token"]),
        refresh_token=str(refreshed["refresh_token"]),
        expires_at=int(refreshed["expires_at"]),
    )
    save_credentials(creds_path, updated)
    return updated


def get_authenticated_client(
    config: StravaConfig,
    *,
    client_factory: Callable[..., Any] = _create_stravalib_client,
) -> tuple[Any, StravaCredentials]:
    """Return an authenticated stravalib Client, running OAuth or token refresh as needed."""
    creds_path = credentials_path_for_config(config)
    creds = load_credentials(creds_path)

    if creds is None:
        creds = run_interactive_oauth(creds_path, client_factory=client_factory)
    elif creds.is_expired():
        creds = refresh_credentials(creds, creds_path, client_factory=client_factory)

    client = client_factory(
        access_token=creds.access_token,
        refresh_token=creds.refresh_token,
        token_expires=creds.expires_at,
    )
    return client, creds
