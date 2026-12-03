"""The FE-origin allow-list that picks where an OAuth callback sends the browser (stage vs www)."""

import pytest

from app.core import fe_origin
from app.core.config import settings

WWW = "https://www.example.test"
STAGE = "https://stage.example.test"


@pytest.fixture(autouse=True)
def _origins(monkeypatch):
    monkeypatch.setattr(settings, "APP_BASE_URL", WWW + "/")
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", [WWW, STAGE, "http://localhost:3000"])


@pytest.mark.parametrize(
    "value,expected",
    [
        (STAGE, STAGE),
        (STAGE + "/", STAGE),
        ("HTTPS://Stage.Example.Test", STAGE),
        (WWW, WWW),  # APP_BASE_URL is always allowed
    ],
)
def test_listed_origins_are_trusted(value, expected):
    assert fe_origin.trusted_origin(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "null",  # sandboxed iframes, file://, some redirects
        "*",
        "https://evil.example.test",
        "https://stage.example.test.evil.test",
        "https://evilstage.example.test",
        "http://stage.example.test",  # scheme must match too
        "https://stage.example.test:8443",  # port must match too
        "https://stage.example.test/path",
        "https://stage.example.test?x=1",
        "https://stage.example.test#frag",
        "https://user@stage.example.test",
        "https://evil.test\\@stage.example.test",
        "//stage.example.test",
        "javascript:alert(1)",
        "https://stage.example.test:notaport",
        "https://" + "a" * 300 + ".test",
    ],
)
def test_anything_else_is_refused(value):
    assert fe_origin.trusted_origin(value) is None
    assert fe_origin.fe_base(value) == WWW


def test_wildcard_in_cors_config_does_not_open_the_list(monkeypatch):
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", ["*"])
    assert fe_origin.trusted_origin("https://evil.example.test") is None
    assert fe_origin.allowed_origins() == {WWW}


def test_fe_base_rechecks_the_list_at_callback_time(monkeypatch):
    assert fe_origin.fe_base(STAGE) == STAGE
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", [WWW])  # stage dropped from config
    assert fe_origin.fe_base(STAGE) == WWW


def test_default_base_falls_back_to_server_host(monkeypatch):
    monkeypatch.setattr(settings, "APP_BASE_URL", "")
    monkeypatch.setattr(settings, "SERVER_HOST", "http://localhost")
    assert fe_origin.fe_base(None) == "http://localhost"


LOOPBACKS = [
    "http://localhost:3000",
    "http://LOCALHOST:3000",
    "http://localhost.:3000",
    "http://a.localhost",
    "http://127.0.0.1:3000",
    "http://127.0.0.2:3000",
    "http://127.1:3000",
    "http://0.0.0.0:3000",
    "http://[::1]:3000",
    "http://[0:0:0:0:0:0:0:1]:3000",
]


@pytest.mark.parametrize("env", ["development", "staging", "production", "Development"])
@pytest.mark.parametrize("local", LOOPBACKS)
def test_loopback_is_never_a_target_on_a_deployed_api(monkeypatch, env, local):
    """Deployed = APP_BASE_URL is a real host. ENVIRONMENT is ignored: it defaults to
    "development", so an .env that leaves it unset must not reopen localhost."""
    monkeypatch.setattr(settings, "ENVIRONMENT", env)
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", [WWW, STAGE, local])
    assert fe_origin.trusted_origin(local) is None
    assert fe_origin.fe_base(local) == WWW
    assert fe_origin.trusted_origin(STAGE) == STAGE


@pytest.mark.parametrize("base", ["http://localhost:3000", "http://127.0.0.1:3000", ""])
def test_loopback_is_a_target_when_the_default_fe_is_local(monkeypatch, base):
    monkeypatch.setattr(settings, "APP_BASE_URL", base)
    monkeypatch.setattr(settings, "SERVER_HOST", "http://localhost")
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", ["http://localhost:3000", STAGE])
    assert fe_origin.trusted_origin("http://localhost:3000") == "http://localhost:3000"
    assert fe_origin.trusted_origin(STAGE) == STAGE


@pytest.mark.parametrize("host", ["localhost.example.test", "mylocalhost.test", "127.example.test"])
def test_names_that_merely_look_local_are_kept(monkeypatch, host):
    origin = f"https://{host}"
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", [WWW, origin])
    assert fe_origin.trusted_origin(origin) == origin
