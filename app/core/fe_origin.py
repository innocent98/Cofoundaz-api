"""Which frontend a browser-round-trip flow returns to.

One API can serve more than one FE (staging serves stage.cofoundaz.com AND www.cofoundaz.com).
Flows that leave the FE for a third party and come back through an API callback (Google sign-in,
Google Calendar connect) must land the browser on the FE that started them, not always on
`APP_BASE_URL`.

Rules, so this can never become an open redirect:
  * the origin is taken ONLY when the flow starts, from the browser's `Origin` header, and kept
    server-side (Redis) or inside a token signed with SECRET_KEY;
  * it must exactly match the allow-list: the CORS origins plus `APP_BASE_URL`. A CORS origin is
    already trusted with credentialed API access, so returning a browser to it grants nothing new;
  * it is checked against the allow-list AGAIN at callback time (an origin dropped from config
    since is no longer honoured), and anything missing or unknown falls back to `APP_BASE_URL`;
  * it is an origin only (scheme + host + port). Callers append their own fixed path.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

from app.core.config import settings


def default_base() -> str:
    """The FE every flow fell back to before this module: `APP_BASE_URL`, else `SERVER_HOST`."""
    return (settings.APP_BASE_URL or settings.SERVER_HOST).rstrip("/")


def _normalise(value: str | None) -> str | None:
    """`scheme://host[:port]`, lower-cased, or None for anything that is not a bare web origin
    (a path, query, fragment, user-info, `null`, a wildcard, a non-http scheme)."""
    if not value or len(value) > 255:
        return None
    try:
        parts = urlsplit(value.strip())
        _ = parts.port  # raises on a malformed port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        return None
    if any(c in parts.netloc for c in "\\*@ "):
        return None
    return f"{parts.scheme}://{parts.netloc}".lower()


def _is_loopback(origin: str) -> bool:
    """localhost, *.localhost, and any loopback or unspecified IP in any spelling (127.0.0.2,
    127.1, 0.0.0.0, the long form of ::1)."""
    host = (urlsplit(origin).hostname or "").rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        try:  # legacy IPv4 shorthand the browser also accepts, e.g. 127.1
            ip = ipaddress.IPv4Address(socket.inet_aton(host))
        except OSError:
            return False
    return ip.is_loopback or ip.is_unspecified


def allowed_origins() -> frozenset[str]:
    """CORS origins + APP_BASE_URL. Loopback origins count only when the default FE is itself on
    loopback (a developer's machine): a `http://localhost:3000` left in a deployed CORS list must
    not become a redirect target that a crafted consent link sends someone else's browser to.
    Keyed on APP_BASE_URL, not ENVIRONMENT, because ENVIRONMENT defaults to "development" and a
    deployed .env may not set it."""
    base = _normalise(default_base())
    local = base is not None and _is_loopback(base)
    candidates = [*settings.BACKEND_CORS_ORIGINS, default_base()]
    return frozenset(
        o for o in (_normalise(c) for c in candidates) if o and (local or not _is_loopback(o))
    )


def trusted_origin(value: str | None) -> str | None:
    """The origin if it is on the allow-list, else None. Never echoes an unlisted value."""
    origin = _normalise(value)
    return origin if origin is not None and origin in allowed_origins() else None


def fe_base(stored_origin: str | None) -> str:
    """Where a callback sends the browser: the stored origin if it is STILL allowed, else the
    default FE."""
    return trusted_origin(stored_origin) or default_base()
