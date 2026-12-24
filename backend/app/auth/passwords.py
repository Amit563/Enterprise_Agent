from __future__ import annotations

from threading import BoundedSemaphore

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_MAX_PASSWORD_LENGTH = 256
_COMMON_PASSWORDS = frozenset(
    {"password", "password123", "letmein", "qwerty", "admin", "companyai"}
)
_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=1, hash_len=32, salt_len=16)
_argon2_slots = BoundedSemaphore(value=2)


def validate_password(password: str) -> None:
    if len(password) < 15:
        raise ValueError("Password must be at least 15 characters long.")
    if len(password) > _MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must not exceed {_MAX_PASSWORD_LENGTH} characters.")
    if password.casefold() in _COMMON_PASSWORDS:
        raise ValueError("Password is too commonly used.")


def hash_password(password: str) -> str:
    validate_password(password)
    with _argon2_slots:
        return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> tuple[bool, bool]:
    try:
        with _argon2_slots:
            valid = _hasher.verify(password_hash, password)
            return valid, valid and _hasher.check_needs_rehash(password_hash)
    except (VerifyMismatchError, InvalidHashError):
        return False, False


def verify_dummy_password(password: str) -> None:
    """Make unknown-user login requests pay a comparable Argon2 verification cost."""
    verify_password(
        "$argon2id$v=19$m=65536,t=2,p=1$c29tZXNhbHQxMjM0NTY3OA$JYK3gvOfJlyVmqCB3/3eeMiPl02bQTMlZ75qc5wHS0I",
        password,
    )
