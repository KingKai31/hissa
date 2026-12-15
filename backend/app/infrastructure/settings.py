"""Typed settings, loaded once at startup.

Responsible for: reading the environment once, validating it, failing loudly.
Must not: supply defaults for anything security-relevant, or be read ad hoc
(callers receive the Settings object; nobody else touches the environment).
"""
from collections.abc import Mapping
from enum import StrEnum

from cryptography.fernet import Fernet
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError, field_validator, model_validator

DEFAULT_LOG_LEVEL = "INFO"
LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
POSTGRES_URL_PREFIXES = ("postgresql://", "postgresql+psycopg://")


class Environment(StrEnum):
    """Deployment environment."""

    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class SettingsError(RuntimeError):
    """Raised when configuration is missing or malformed. Never contains values."""


class Settings(BaseModel):
    """Validated configuration."""

    model_config = ConfigDict(frozen=True)

    environment: Environment
    debug: bool
    database_url: SecretStr
    field_key: SecretStr
    log_level: str = DEFAULT_LOG_LEVEL
    cors_origin: str | None = None

    @field_validator("database_url")
    @classmethod
    def _db_url(cls, v: SecretStr) -> SecretStr:
        if not v.get_secret_value().startswith(POSTGRES_URL_PREFIXES):
            raise ValueError("must be a PostgreSQL URL")
        return v

    @field_validator("field_key")
    @classmethod
    def _field_key(cls, v: SecretStr) -> SecretStr:
        try:
            Fernet(v.get_secret_value().encode())
        except ValueError as exc:
            raise ValueError("must be a valid Fernet key") from exc
        return v

    @field_validator("log_level")
    @classmethod
    def _log_level(cls, v: str) -> str:
        if v not in LOG_LEVELS:
            raise ValueError("must be a standard log level")
        return v

    @field_validator("cors_origin")
    @classmethod
    def _cors_origin(cls, v: str | None) -> str | None:
        if v is None:
            return None
        u = urlsplit(v)
        if u.scheme not in ("http", "https") or not u.hostname or u.path or u.query or u.fragment or "*" in v:
            raise ValueError("must be one exact origin, no wildcard, no path")
        return v

    @model_validator(mode="after")
    def _debug_only_local(self) -> "Settings":
        if self.debug and self.environment is not Environment.LOCAL:
            raise ValueError("debug may be enabled only when environment is local")
        return self

    @model_validator(mode="after")
    def _cors_required_when_deployed(self) -> "Settings":
        if self.environment in (Environment.STAGING, Environment.PRODUCTION) and not self.cors_origin:
            raise ValueError("cors_origin is required in staging and production")
        return self


VAR_ENV = "HISSA_ENV"
VAR_DEBUG = "HISSA_DEBUG"
VAR_DATABASE_URL = "DATABASE_URL"
VAR_FIELD_KEY = "FIELD_KEY"
VAR_LOG_LEVEL = "HISSA_LOG_LEVEL"
VAR_CORS_ORIGIN = "HISSA_CORS_ORIGIN"
_REQUIRED = (VAR_ENV, VAR_DEBUG, VAR_DATABASE_URL, VAR_FIELD_KEY)


def _parse_bool(raw: str) -> bool:
    lowered = raw.strip().lower()
    if lowered in ("true", "1"):
        return True
    if lowered in ("false", "0"):
        return False
    raise SettingsError(VAR_DEBUG + " must be true or false")


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Build Settings from a mapping (pass os.environ once, at startup).

    Raises SettingsError naming the offending variables, never their values.
    """
    missing = [n for n in _REQUIRED if not environ.get(n, "").strip()]
    if missing:
        raise SettingsError("missing required settings: " + ", ".join(missing))
    try:
        return Settings(
            environment=Environment(environ[VAR_ENV].strip().lower()),
            debug=_parse_bool(environ[VAR_DEBUG]),
            database_url=SecretStr(environ[VAR_DATABASE_URL]),
            field_key=SecretStr(environ[VAR_FIELD_KEY]),
            log_level=environ.get(VAR_LOG_LEVEL, DEFAULT_LOG_LEVEL).strip().upper(),
            cors_origin=environ.get(VAR_CORS_ORIGIN, "").strip().rstrip("/") or None,
        )
    except ValidationError as exc:
        fields = sorted({str(e["loc"][0]) if e["loc"] else str(e["msg"]) for e in exc.errors()})
        raise SettingsError("invalid settings: " + ", ".join(fields)) from None
    except ValueError:
        raise SettingsError("invalid settings: " + VAR_ENV) from None
