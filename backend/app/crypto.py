import os

from cryptography.fernet import Fernet
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator


def _fernet() -> Fernet:
    key = os.environ.get("FIELD_KEY")
    if not key:
        raise RuntimeError("FIELD_KEY is not set")
    return Fernet(key.encode())


class EncryptedString(TypeDecorator):
    """App-level Fernet encryption; the DB only ever sees ciphertext."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else _fernet().encrypt(value.encode()).decode()

    def process_result_value(self, value, dialect):
        return None if value is None else _fernet().decrypt(value.encode()).decode()
