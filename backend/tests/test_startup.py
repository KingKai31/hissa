"""The app loads settings once at startup and refuses to start on a bad configuration."""
import logging

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.infrastructure.settings import SettingsError
from app.main import app

REQUIRED = ("HISSA_ENV", "HISSA_DEBUG", "DATABASE_URL", "FIELD_KEY")


@pytest.fixture(autouse=True)
def _restore_logging():
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers, root.level = handlers, level


def test_startup_fails_loudly_when_environment_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in REQUIRED:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(SettingsError, match="HISSA_ENV"), TestClient(app):
        pass


def test_startup_refuses_debug_outside_local(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HISSA_ENV", "production")
    monkeypatch.setenv("HISSA_CORS_ORIGIN", "https://app.example.test")
    monkeypatch.setenv("HISSA_DEBUG", "true")
    monkeypatch.setenv("FIELD_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@localhost/db")
    with pytest.raises(SettingsError, match="debug"), TestClient(app):
        pass


def test_startup_succeeds_with_valid_settings_and_health_leaks_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HISSA_ENV", "test")
    monkeypatch.setenv("HISSA_DEBUG", "false")
    monkeypatch.setenv("FIELD_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@localhost/db")
    with TestClient(app) as client:
        r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"ok": True} and "X-Correlation-ID" in r.headers
    assert app.debug is False


def _env(monkeypatch: pytest.MonkeyPatch, env: str, origin: str | None) -> None:
    monkeypatch.setenv("HISSA_ENV", env)
    monkeypatch.setenv("HISSA_DEBUG", "false")
    monkeypatch.setenv("FIELD_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@localhost/db")
    if origin is None:
        monkeypatch.delenv("HISSA_CORS_ORIGIN", raising=False)
    else:
        monkeypatch.setenv("HISSA_CORS_ORIGIN", origin)


def test_cors_allows_only_the_configured_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    _env(monkeypatch, "production", "https://app.example.test/")
    with TestClient(app) as c:
        ok = c.get("/health", headers={"Origin": "https://app.example.test"})
        bad = c.get("/health", headers={"Origin": "https://evil.example.test"})
    assert ok.headers["access-control-allow-origin"] == "https://app.example.test"
    assert "access-control-allow-origin" not in bad.headers


def test_cors_preflight_allows_the_api_key_header(monkeypatch: pytest.MonkeyPatch) -> None:
    _env(monkeypatch, "production", "https://app.example.test")
    with TestClient(app) as c:
        r = c.options("/cases", headers={"Origin": "https://app.example.test", "Access-Control-Request-Method": "GET",
                                         "Access-Control-Request-Headers": "x-api-key"})
    assert r.status_code == 200 and "x-api-key" in r.headers["access-control-allow-headers"].lower()


@pytest.mark.parametrize("origin", [None, "*", "https://*.example.test", "https://a.test/path", "ftp://a.test"])
def test_deployed_env_refuses_missing_or_wildcard_origin(monkeypatch: pytest.MonkeyPatch, origin: str | None) -> None:
    _env(monkeypatch, "production", origin)
    with pytest.raises(SettingsError, match="cors_origin"), TestClient(app):
        pass


def test_no_origin_configured_means_no_cors_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    _env(monkeypatch, "test", None)
    with TestClient(app) as c:
        r = c.get("/health", headers={"Origin": "https://a.test"})
    assert "access-control-allow-origin" not in r.headers
