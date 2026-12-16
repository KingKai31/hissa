"""Stops the test suite before it can drop or truncate a database that is not disposable.

Responsible for: deciding, from the URL and environment alone, whether the destructive fixtures may run.
Must not: open a connection, or put a password in its message.
"""
from collections.abc import Mapping

from sqlalchemy.engine import URL

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
# libpq settings that send a connection somewhere other than the URL says
REDIRECT_QUERY = ("host", "hostaddr", "service", "dbname")
REDIRECT_ENV = ("PGHOSTADDR", "PGSERVICE")


class UnsafeTestDatabaseError(RuntimeError):
    """The tests were pointed at a database they are not allowed to destroy."""


def check_test_database(url: URL, environ: Mapping[str, str]) -> None:
    """Allow a local host only. There is deliberately no override."""
    redirected = any(k in url.query for k in REDIRECT_QUERY) or any(environ.get(k) for k in REDIRECT_ENV)
    if url.host in LOCAL_HOSTS and not redirected:
        return
    raise UnsafeTestDatabaseError(
        f"REFUSING TO RUN TESTS: they drop and truncate tables, and DATABASE_URL points at host {url.host!r}"
        f"{' (redirected by connection settings)' if redirected else ''}. Set DATABASE_URL to a database on "
        "localhost, 127.0.0.1 or ::1. There is no override for a remote host."
    )
