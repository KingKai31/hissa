"""The suite refuses to run against a database it must not destroy."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

from tests.db_guard import UnsafeTestDatabaseError, check_test_database

REMOTE = "postgresql+psycopg://u:s3cret@db.example.invalid:5432/postgres"  # pragma: allowlist secret


@pytest.mark.parametrize(("url", "environ"), [
    (REMOTE, {}),
    (REMOTE, {"HISSA_TEST_DB": "hissa_test_disposable"}),
    ("postgresql://u@localhost.evil.invalid/x", {}),
    ("postgresql:///x", {}),
    ("postgresql://u@localhost/x?host=db.example.invalid", {}),
    ("postgresql://u@127.0.0.1/x", {"PGHOSTADDR": "203.0.113.1"}),
])
def test_refused(url, environ) -> None:
    with pytest.raises(UnsafeTestDatabaseError, match="REFUSING TO RUN TESTS") as e:
        check_test_database(make_url(url), environ)
    assert "s3cret" not in str(e.value)


@pytest.mark.parametrize("url", [
    "postgresql://u@localhost/postgres",
    "postgresql://u@127.0.0.1:5433/postgres",
    "postgresql://u@[::1]:5432/postgres",
])
def test_allowed(url) -> None:
    check_test_database(make_url(url), {})


def test_pytest_itself_stops_on_a_remote_url() -> None:
    env = os.environ | {"DATABASE_URL": REMOTE, "HISSA_TEST_DB": "hissa_test_disposable"}
    r = subprocess.run([sys.executable, "-m", "pytest", "tests/test_db_guard.py", "--collect-only", "-q"],  # noqa: S603
                       cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True, timeout=60)
    out = r.stdout + r.stderr
    assert r.returncode != 0 and "UnsafeTestDatabaseError: REFUSING TO RUN TESTS" in out
