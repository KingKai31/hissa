"""Logging: JSON shape, correlation id, secret redaction."""
import io
import json
import logging

import pytest

from app.domain.context import CORRELATION_ID_UNSET, set_correlation_id
from app.infrastructure.logging import REDACTED, configure_logging

FERNET_SHAPED = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ="  # pragma: allowlist secret
API_KEY_SHAPED = "hk_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"  # pragma: allowlist secret
URL_WITH_CREDS = "postgresql://svc:hunter2pass@db.internal:5432/hissa"  # pragma: allowlist secret
NESTED_PASSWORD = "pw-in-dict"  # pragma: allowlist secret
BEARER = "Bearer abcdefghijklmnop1234567890"


@pytest.fixture
def stream() -> io.StringIO:
    buf = io.StringIO()
    configure_logging("INFO", buf)
    yield buf
    logging.getLogger().handlers = []
    set_correlation_id(CORRELATION_ID_UNSET)


def _last(buf: io.StringIO) -> dict:
    return json.loads(buf.getvalue().strip().splitlines()[-1])


def test_output_is_json_with_correlation_id(stream: io.StringIO) -> None:
    set_correlation_id("req-12345678")
    logging.getLogger("t").info("hello")
    row = _last(stream)
    assert row["message"] == "hello" and row["correlation_id"] == "req-12345678"
    assert row["level"] == "INFO"


@pytest.mark.parametrize("secret", [FERNET_SHAPED, API_KEY_SHAPED, URL_WITH_CREDS, BEARER])
def test_secret_shaped_value_never_reaches_output(stream: io.StringIO, secret: str) -> None:
    logging.getLogger("t").info("value is %s", secret)
    logging.getLogger("t").info("fine", extra={"note": secret})
    assert secret not in stream.getvalue()
    assert REDACTED in stream.getvalue()


@pytest.mark.parametrize("key", ["password", "api_key", "Authorization", "field_key", "refresh_token"])
def test_deny_listed_key_names_are_redacted(stream: io.StringIO, key: str) -> None:
    logging.getLogger("t").info("x", extra={key: "plain-looking-value"})
    assert "plain-looking-value" not in stream.getvalue()
    assert _last(stream)[key] == REDACTED


def test_nested_structures_are_redacted(stream: io.StringIO) -> None:
    nested = {"inner": {"password": NESTED_PASSWORD}, "l": [BEARER]}
    logging.getLogger("t").info("x", extra={"ctx": nested})
    assert NESTED_PASSWORD not in stream.getvalue() and BEARER not in stream.getvalue()


def test_exception_text_is_redacted(stream: io.StringIO) -> None:
    try:
        raise RuntimeError(URL_WITH_CREDS)
    except RuntimeError:
        logging.getLogger("t").exception("boom")
    assert "hunter2pass" not in stream.getvalue()
