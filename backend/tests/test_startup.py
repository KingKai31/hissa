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
