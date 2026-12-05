import base64
from collections.abc import Iterator

import pytest
from sqlalchemy import Column, Integer, MetaData, Table, insert, select, text
from typer.testing import CliRunner

from app.cli import cli
from app.core import crypto
from app.core.crypto import CryptoError, EncryptedText, Keyring
from app.core.database import Database
from app.main import create_app
from tests.conftest import SettingsFactory

OLD, NEW = b"o" * 32, b"n" * 32
SECRET = "very-private-text தமிழ்"


@pytest.fixture
def keyring() -> Iterator[Keyring]:
    ring = Keyring({"k1": OLD}, "k1")
    crypto.configure(ring)
    yield ring


@pytest.mark.parametrize("value", [SECRET, "", "x" * 20_000])
def test_round_trip(keyring: Keyring, value: str) -> None:
    stored = crypto.encrypt(value)
    assert stored.startswith("v1:k1:")
    assert crypto.decrypt(stored) == value


def test_every_encryption_uses_a_new_nonce(keyring: Keyring) -> None:
    assert crypto.encrypt(SECRET) != crypto.encrypt(SECRET)


def test_modified_ciphertext_fails(keyring: Keyring) -> None:
    version, key_id, payload = crypto.encrypt(SECRET).split(":")
    data = bytearray(base64.b64decode(payload))
    data[-1] ^= 1
    with pytest.raises(CryptoError, match="could not be decrypted"):
        crypto.decrypt(f"{version}:{key_id}:{base64.b64encode(bytes(data)).decode()}")


@pytest.mark.parametrize("stored", ["", "plain text", "v2:k1:AAAA", "v1:k1:!!!", "v1:k1:"])
def test_malformed_values_fail(keyring: Keyring, stored: str) -> None:
    with pytest.raises(CryptoError):
        crypto.decrypt(stored)


def test_unknown_key_id_fails(keyring: Keyring) -> None:
    stored = Keyring({"other": NEW}, "other").encrypt(SECRET)
    with pytest.raises(CryptoError, match="unknown key id"):
        crypto.decrypt(stored)


def test_changing_the_key_id_fails_even_with_the_same_key() -> None:
    ring = Keyring({"a": OLD, "b": OLD}, "a")
    with pytest.raises(CryptoError):
        ring.decrypt(ring.encrypt(SECRET).replace("v1:a:", "v1:b:"))


def test_rotation_reads_old_values_and_writes_with_the_active_key() -> None:
    old_value = Keyring({"k1": OLD}, "k1").encrypt(SECRET)
    rotated = Keyring({"k1": OLD, "k2": NEW}, "k2")
    assert rotated.decrypt(old_value) == SECRET
    assert rotated.encrypt(SECRET).startswith("v1:k2:")


def test_active_key_must_exist() -> None:
    with pytest.raises(CryptoError):
        Keyring({"k1": OLD}, "k2")


def test_using_encryption_before_configuring_fails() -> None:
    with pytest.raises(CryptoError, match="not been configured"):
        crypto.encrypt(SECRET)


def test_creating_the_app_configures_encryption(make_settings: SettingsFactory) -> None:
    create_app(make_settings())
    assert crypto.decrypt(crypto.encrypt(SECRET)) == SECRET


@pytest.mark.anyio
async def test_encrypted_column_never_stores_plain_text(
    keyring: Keyring, database_url: str
) -> None:
    metadata = MetaData()
    table = Table(
        "samples",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("body", EncryptedText),
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.run_sync(metadata.create_all)
        await connection.execute(
            insert(table), [{"id": 1, "body": SECRET}, {"id": 2, "body": None}]
        )
        raw = (await connection.execute(text("select body from samples order by id"))).scalars()
        first, second = raw.all()
        read = (await connection.execute(select(table.c.body).order_by(table.c.id))).scalars().all()
    await database.dispose()
    assert first.startswith("v1:k1:")
    assert "private" not in first
    assert second is None
    assert read == [SECRET, None]


def test_generate_key_command_prints_a_usable_key(make_settings: SettingsFactory) -> None:
    result = CliRunner().invoke(cli, ["generate-key"])
    assert result.exit_code == 0
    key = result.stdout.strip()
    assert make_settings(data_keys={"k1": key}).active_key_id == "k1"
    assert key != crypto.generate_key()
