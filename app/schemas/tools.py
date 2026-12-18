"""Request bodies for the Tools directory (design 2026-12-18 §4-5).

Field checks that need no database live here (https + public host, the Connect allow-list, the
maker line); uniqueness (slug, name ignoring case) is checked by the service.
"""

import ipaddress
import re
import uuid
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

from app.db.models.enums import ToolCategory, ToolClickKind, ToolPrice
from app.schemas.staff import Reason

# D-TOOL-7: Connect deep-links to an existing screen, chosen from this list, never free text.
CONNECT_ROUTES: tuple[str, ...] = ("/finance/integrations",)

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Hosts that are never a public website, whatever DNS says.
_PRIVATE_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".corp", ".test")

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
OneLiner = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Maker = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]
Url = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Slug = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _invalid(message: str) -> PydanticCustomError:
    """A field error whose message reaches the FE as written (no "Value error, " prefix)."""
    return PydanticCustomError("tool_field", message)


def check_public_https_url(value: str) -> str:
    """`https://` with a public host: no other scheme, no credentials, no IP that isn't globally
    routable, no `localhost` or private-network suffix, and a dotted host name."""
    parts = urlsplit(value)
    if parts.scheme.lower() != "https":
        raise _invalid("The link must start with https://.")
    if parts.username is not None or parts.password is not None:
        raise _invalid("The link can't carry a username or password.")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise _invalid("The link needs a website address after https://.")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if not ip.is_global:
            raise _invalid("The link must point to a public website.")
        return value
    if host == "localhost" or host.endswith(_PRIVATE_SUFFIXES) or "." not in host:
        raise _invalid("The link must point to a public website.")
    return value


def _check_connect(value: str | None) -> str | None:
    if value is not None and value not in CONNECT_ROUTES:
        allowed = ", ".join(CONNECT_ROUTES)
        raise _invalid(f"Connect can only open one of: {allowed}.")
    return value


def _check_maker(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    # D-TOOL-4: tools are made by people on our team, never "built by Cofoundaz".
    if "cofoundaz" in value.lower():
        raise _invalid("The maker line can't name Cofoundaz as the maker.")
    return value


def _check_slug(value: str | None) -> str | None:
    if value is not None and not _SLUG.match(value):
        raise _invalid("Use lowercase letters, numbers and single hyphens.")
    return value


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _ToolChecks(_Strict):
    """Field checks shared by create and update (a null in an update skips them)."""

    @field_validator("url", check_fields=False)
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return None if v is None else check_public_https_url(v)

    @field_validator("connect_route", check_fields=False)
    @classmethod
    def _connect(cls, v: str | None) -> str | None:
        return _check_connect(v)

    @field_validator("maker", check_fields=False)
    @classmethod
    def _maker(cls, v: str | None) -> str | None:
        return _check_maker(v)

    @field_validator("slug", check_fields=False)
    @classmethod
    def _slug(cls, v: str | None) -> str | None:
        return _check_slug(v)

    @field_validator("description", check_fields=False)
    @classmethod
    def _description(cls, v: str | None) -> str | None:
        return v or None


class ToolCreate(_ToolChecks):
    name: Name
    slug: Slug | None = None
    one_liner: OneLiner
    description: Description | None = None
    category: ToolCategory
    price: ToolPrice
    url: Url
    featured: bool = False
    maker: Maker | None = None
    connect_route: str | None = None
    earns_commission: bool = False
    reason: Reason


class ToolUpdate(_ToolChecks):
    """Only the fields sent change. `description`, `maker` and `connect_route` accept null to
    clear them; a null for any other field is refused by the service."""

    name: Name | None = None
    slug: Slug | None = None
    one_liner: OneLiner | None = None
    description: Description | None = None
    category: ToolCategory | None = None
    price: ToolPrice | None = None
    url: Url | None = None
    featured: bool | None = None
    maker: Maker | None = None
    connect_route: str | None = None
    earns_commission: bool | None = None
    reason: Reason


class ToolOrderRequest(_Strict):
    """Every tool's id, in the new order (hidden tools included)."""

    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    reason: Reason


class ToolReasonRequest(_Strict):
    reason: Reason


class ToolClickRequest(_Strict):
    kind: ToolClickKind
