"""Argon2id hashing for passwords and recovery codes. Hashing runs in a worker thread."""

import secrets
from functools import cache

from anyio import to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128

# Library defaults, which use Argon2id.
hasher = PasswordHasher()


async def hash_secret(secret: str) -> str:
    return await to_thread.run_sync(hasher.hash, secret)


def _matches(stored_hash: str, secret: str) -> bool:
    try:
        return hasher.verify(stored_hash, secret)
    except (VerificationError, InvalidHashError):
        return False


async def verify_secret(stored_hash: str, secret: str) -> bool:
    return await to_thread.run_sync(_matches, stored_hash, secret)


@cache
def _dummy_hash() -> str:
    return hasher.hash(secrets.token_urlsafe(16))


async def waste_time_like_a_check(secret: str) -> None:
    """Used when there is no account, so that the response takes as long as a wrong password."""
    await verify_secret(await to_thread.run_sync(_dummy_hash), secret)


def needs_rehash(stored_hash: str) -> bool:
    return hasher.check_needs_rehash(stored_hash)


def check_new_password(password: str) -> None:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters."
        )
