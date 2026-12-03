"""The FE-origin allow-list that picks where an OAuth callback sends the browser (stage vs www)."""

import pytest

from app.core import fe_origin
from app.core.config import settings

WWW = "https://www.example.test"
STAGE = "https://stage.example.test"


@pytest.fixture(autouse=True)
def _origins(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "APP_BASE_URL", WWW + "/")
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", [WWW, STAGE, "http://localhost:3000"])


@pytest.mark.parametrize(
    "value,expected",
    [
        (STAGE, STAGE),
        (STAGE + "/", STAGE),
        ("HTTPS://Stage.Example.Test", STAGE),
        ("http://localhost:3000", "http://localhost:3000"),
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


@pytest.mark.parametrize("env", ["staging", "production"])
@pytest.mark.parametrize(
    "local",
    ["http://localhost:3000", "http://127.0.0.1:3000", "http://[::1]:3000", "http://a.localhost"],
)
def test_loopback_is_only_a_target_in_local_environments(monkeypatch, env, local):
    monkeypatch.setattr(settings, "BACKEND_CORS_ORIGINS", [WWW, STAGE, local])
    assert fe_origin.trusted_origin(local) == local  # development
    monkeypatch.setattr(settings, "ENVIRONMENT", env)
    assert fe_origin.trusted_origin(local) is None
    assert fe_origin.fe_base(local) == WWW
    assert fe_origin.trusted_origin(STAGE) == STAGE
