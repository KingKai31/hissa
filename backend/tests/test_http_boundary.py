"""Correlation id on every response; unexpected errors leak nothing."""
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.interface.correlation import CORRELATION_HEADER, CorrelationIdMiddleware
from app.interface.errors import INTERNAL_ERROR_CODE, internal_error_response


def _app() -> FastAPI:
    app = FastAPI(debug=False)
    app.add_middleware(CorrelationIdMiddleware)
    app.add_exception_handler(Exception, internal_error_response)

    @app.get("/ok")
    def ok() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("SELECT * FROM persons /srv/backend/app/secret.py")

    return app


def test_response_carries_generated_correlation_id() -> None:
    r = TestClient(_app()).get("/ok")
    assert len(r.headers[CORRELATION_HEADER]) == 32


def test_well_formed_inbound_id_is_adopted_and_malformed_replaced() -> None:
    c = TestClient(_app())
    assert c.get("/ok", headers={CORRELATION_HEADER: "abc-12345678"}).headers[CORRELATION_HEADER] == "abc-12345678"
    bad = c.get("/ok", headers={CORRELATION_HEADER: "x\ninjected"}).headers[CORRELATION_HEADER]
    assert bad != "x\ninjected" and len(bad) == 32


def test_unhandled_error_returns_code_and_id_only(caplog) -> None:
    c = TestClient(_app(), raise_server_exceptions=False)
    with caplog.at_level(logging.ERROR, logger="hissa.errors"):
        r = c.get("/boom")
    body = r.json()
    cid = r.headers[CORRELATION_HEADER]
    assert r.status_code == 500
    assert body == {"error": {"code": INTERNAL_ERROR_CODE, "correlation_id": cid}}
    assert "SELECT" not in r.text and "/srv" not in r.text and "Traceback" not in r.text
    assert any(rec.exc_info for rec in caplog.records)
