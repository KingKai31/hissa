"""Structured JSON logging with correlation id and secret redaction.

Responsible for: JSON log formatting, correlation-id injection, redaction of
secret-named keys and secret-shaped values before anything is emitted.
Must not: log request bodies wholesale, or format anything outside this module.
"""
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from app.domain.context import get_correlation_id

REDACTED = "[REDACTED]"
DENY_KEY_FRAGMENTS = (
    "password", "passwd", "secret", "token", "api_key", "apikey", "authorization",
    "cookie", "field_key", "private_key", "database_url", "credential", "x-api-key",
)
SECRET_VALUE_PATTERNS = (
    re.compile(r"hk_[A-Za-z0-9_\-]{20,}"),  # operator API keys
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}", re.IGNORECASE),
    re.compile(r"[a-z+]+://[^\s:/@]+:[^\s@]+@"),  # credentials inside a URL
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{43}=(?![A-Za-z0-9])"),  # Fernet-shaped key
)
_RESERVED = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None)).keys()) | {"message", "asctime"}


def _key_is_secret(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in DENY_KEY_FRAGMENTS)


def redact_text(text: str) -> str:
    """Replace secret-shaped substrings in free text."""
    for pattern in SECRET_VALUE_PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text


def redact_value(value: Any, key: str = "") -> Any:
    """Redact by key name, then by value shape; recurses into containers."""
    if key and _key_is_secret(key):
        return REDACTED
    if isinstance(value, dict):
        return {str(k): redact_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


class RedactionFilter(logging.Filter):
    """Scrubs the message, arguments and extra fields of every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_text(record.getMessage())
        record.args = None
        for name, value in list(vars(record).items()):
            if name not in _RESERVED:
                setattr(record, name, redact_value(value, name))
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        body: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": get_correlation_id(),
        }
        for name, value in vars(record).items():
            if name not in _RESERVED:
                body[name] = value
        if record.exc_info:
            body["exception"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(body, default=str, ensure_ascii=True)


def configure_logging(level: str, stream: Any = None) -> None:
    """Install the JSON handler with the redaction filter on the root logger."""
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactionFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
