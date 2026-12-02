"""Server mode: read from the RoboScope server the user configured.

The server address and API token come only from the environment
(ROBOSCOPE_URL, ROBOSCOPE_TOKEN); the token is sent as a Bearer header and is
never written or printed. This is the one non-localhost destination the CLI
talks to, and only when ROBOSCOPE_URL is set.
"""

import json
import os
import ssl
import urllib.error
import urllib.request
from urllib.parse import urlsplit

URL_VAR = "ROBOSCOPE_URL"
TOKEN_VAR = "ROBOSCOPE_TOKEN"
INSECURE_VAR = "INSECURE_TLS"  # true: certificates are not verified (corporate MITM proxies)
TIMEOUT = 30


class ServerError(Exception):
    """A one-line reason the server request failed."""


def get(path):
    """GET `/api/v1/<path>` from the configured server and return the decoded JSON."""
    return _send(path)


def post(path, body):
    """POST `body` as JSON to `/api/v1/<path>` and return the decoded JSON answer."""
    return _send(path, json.dumps(body).encode())


def _send(path, data=None):
    base, token = os.environ.get(URL_VAR), os.environ.get(TOKEN_VAR)
    if not base or not token:
        raise ServerError(f"server mode needs {URL_VAR} and {TOKEN_VAR} in the environment")
    if not base.startswith(("http://", "https://")):
        raise ServerError(f"{URL_VAR} must start with http:// or https://")
    # Messages name the server without any user:password@ in ROBOSCOPE_URL.
    parts = urlsplit(base)
    shown = parts._replace(netloc=parts.netloc.rpartition("@")[2]).geturl()
    request = urllib.request.Request(f"{base.rstrip('/')}/api/v1/{path}", data=data)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    # Unredirected: a redirect to another host must not carry the token.
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    # The backend's INSECURE_TLS switch, read the same way (CLAUDE.md, the insecure-TLS seam).
    insecure = os.environ.get(INSECURE_VAR, "").strip().lower() in ("1", "true", "yes", "on")
    context = ssl._create_unverified_context() if insecure else None
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT, context=context) as response:
            return json.load(response)
    except urllib.error.HTTPError as err:
        raise ServerError(f"server refused ({err.code}): {_detail(err)}") from None
    except (urllib.error.URLError, OSError) as err:
        raise ServerError(f"cannot reach {shown}: {getattr(err, 'reason', err)}") from None
    except ValueError:
        raise ServerError(
            f"{shown} did not answer with JSON; is {URL_VAR} a RoboScope server?"
        ) from None


def _detail(err):
    try:
        detail = json.load(err).get("detail")
    except (ValueError, AttributeError):
        detail = None
    return detail if isinstance(detail, str) else err.reason
