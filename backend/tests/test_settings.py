"""Settings: loud failure on missing or malformed values; DEBUG only in local."""
import pytest
from cryptography.fernet import Fernet

from app.infrastructure.settings import Environment, SettingsError, load_settings

DB_URL = "postgresql+psycopg://user:pw@localhost:5433/db"  # pragma: allowlist secret


def _env(**over: str) -> dict[str, str]:
    base = {"HISSA_ENV": "production", "HISSA_DEBUG": "false",
            "HISSA_CORS_ORIGIN": "https://app.example.test", "DATABASE_URL": DB_URL,
            "FIELD_KEY": Fernet.generate_key().decode()}
    base.update(over)
    return {k: v for k, v in base.items() if v is not None}


def test_valid_settings_load() -> None:
    s = load_settings(_env())
    assert s.environment is Environment.PRODUCTION and s.debug is False


@pytest.mark.parametrize("name", ["HISSA_ENV", "HISSA_DEBUG", "DATABASE_URL", "FIELD_KEY"])
def test_missing_required_value_fails_loudly(name: str) -> None:
    env = _env()
    del env[name]
    with pytest.raises(SettingsError, match=name):
        load_settings(env)


def test_blank_value_counts_as_missing() -> None:
    with pytest.raises(SettingsError, match="FIELD_KEY"):
        load_settings(_env(FIELD_KEY="  "))


@pytest.mark.parametrize("over,field", [
    ({"DATABASE_URL": "mysql://x"}, "database_url"),
    ({"FIELD_KEY": "not-a-fernet-key"}, "field_key"),
    ({"HISSA_LOG_LEVEL": "LOUD"}, "log_level"),
])
def test_malformed_value_fails_and_error_names_field_not_value(over: dict[str, str], field: str) -> None:
    with pytest.raises(SettingsError) as exc:
        load_settings(_env(**over))
    assert field in str(exc.value)
    assert list(over.values())[0] not in str(exc.value)


def test_unknown_environment_rejected() -> None:
    with pytest.raises(SettingsError):
        load_settings(_env(HISSA_ENV="prod"))


def test_debug_must_be_boolean() -> None:
    with pytest.raises(SettingsError, match="HISSA_DEBUG"):
        load_settings(_env(HISSA_DEBUG="maybe"))


@pytest.mark.parametrize("environment", ["test", "staging", "production"])
def test_debug_forced_off_outside_local(environment: str) -> None:
    with pytest.raises(SettingsError, match="debug"):
        load_settings(_env(HISSA_ENV=environment, HISSA_DEBUG="true"))


def test_debug_allowed_in_local() -> None:
    assert load_settings(_env(HISSA_ENV="local", HISSA_DEBUG="true")).debug is True


def test_secrets_are_masked_in_repr() -> None:
    env = _env()
    text = repr(load_settings(env))
    assert env["FIELD_KEY"] not in text and "pw@" not in text


def test_supabase_session_pooler_url_is_rewritten_for_psycopg3(monkeypatch) -> None:
    from app.config import database_url

    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres.abc@aws-0-x.pooler.supabase.com:5432/postgres")
    assert database_url() == "postgresql+psycopg://postgres.abc@aws-0-x.pooler.supabase.com:5432/postgres"
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h/db")
    assert database_url() == "postgresql+psycopg://u:p@h/db"
