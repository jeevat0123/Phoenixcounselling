import asyncio
from collections.abc import Sequence
from pathlib import Path

import pytest
from alembic.config import Config
from click.testing import Result
from sqlalchemy import select
from typer.testing import CliRunner

from app.audit.models import AuditEvent
from app.auth import passwords
from app.auth.models import User
from app.cli import cli
from app.core import crypto
from app.core.database import Database
from tests.conftest import TEST_KEY

PASSWORD = "correct-horse-battery"
EMAIL = "someone@example.test"
CREATE = ["create-user", "--email", EMAIL, "--name", "Test Person", "--role", "admin"]


@pytest.fixture(autouse=True)
def command_line_settings(
    database_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Away from admin-api/, so that the developer's own .env is never read.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ADMIN_DATABASE_URL", database_url)
    monkeypatch.setenv("ADMIN_DATA_KEYS", f'{{"k1":"{TEST_KEY}"}}')
    monkeypatch.setenv("ADMIN_ACTIVE_KEY_ID", "k1")


def run(args: list[str], password: str = PASSWORD) -> Result:
    return CliRunner().invoke(cli, args, input=f"{password}\n{password}\n")


def stored_users(database_url: str) -> tuple[Sequence[User], Sequence[str]]:
    async def read() -> tuple[Sequence[User], Sequence[str]]:
        database = Database(database_url)
        async with database.sessions() as db:
            users = (await db.scalars(select(User))).all()
            actions = (await db.scalars(select(AuditEvent.action))).all()
        await database.dispose()
        return users, actions

    crypto.configure(crypto.Keyring({"k1": b"t" * 32}, "k1"))
    return asyncio.run(read())


def test_create_reset_and_disable(alembic_config: Config, database_url: str) -> None:
    result = run(CREATE)
    assert result.exit_code == 0, result.output
    assert PASSWORD not in result.output
    [user], actions = stored_users(database_url)
    assert (user.email, user.role, user.is_active) == (EMAIL, "admin", True)
    assert actions == ["user.created"]
    assert run(["reset-mfa", "--email", EMAIL.upper()]).exit_code == 0
    assert run(["disable-user", "--email", EMAIL]).exit_code == 0
    [user], actions = stored_users(database_url)
    assert user.is_active is False
    assert sorted(actions) == ["user.created", "user.updated", "user.updated"]


@pytest.mark.parametrize("temporary", [False, True])
def test_reset_password(alembic_config: Config, database_url: str, temporary: bool) -> None:
    assert run(CREATE).exit_code == 0
    [before], _ = stored_users(database_url)
    flag = ["--temporary"] if temporary else []
    new = "another-long-password"
    result = run(["reset-password", "--email", EMAIL, *flag], new)
    assert result.exit_code == 0, result.output
    assert new not in result.output
    [after], actions = stored_users(database_url)
    assert after.password_hash != before.password_hash
    assert asyncio.run(passwords.verify_secret(after.password_hash, new))
    assert after.must_change_password is temporary
    assert actions.count("user.updated") == 1


@pytest.mark.parametrize(
    ("args", "password", "message"),
    [
        (CREATE, "too-short", "12 to 128"),
        (["create-user", "--email", "bad", "--name", "A", "--role", "admin"], PASSWORD, "email"),
        (["create-user", "--email", EMAIL, "--name", " ", "--role", "admin"], PASSWORD, "name"),
        (["disable-user", "--email", EMAIL], PASSWORD, "No account"),
        (["reset-mfa", "--email", EMAIL], PASSWORD, "No account"),
        (["reset-password", "--email", EMAIL], PASSWORD, "No account"),
        (["reset-password", "--email", EMAIL], "too-short", "12 to 128"),
    ],
)
def test_problems_are_explained(
    alembic_config: Config, args: list[str], password: str, message: str
) -> None:
    result = run(args, password)
    assert result.exit_code == 1
    assert message in result.output
    assert password not in result.output


def test_duplicate_email_is_refused(alembic_config: Config) -> None:
    assert run(CREATE).exit_code == 0
    result = run(CREATE)
    assert result.exit_code == 1
    assert "already exists" in result.output


def test_database_without_tables_is_explained() -> None:
    result = run(CREATE)
    assert result.exit_code == 1
    assert "alembic upgrade head" in result.output


def test_missing_settings_are_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADMIN_DATA_KEYS")
    result = run(CREATE)
    assert result.exit_code == 1
    assert "Settings are incomplete" in result.output


def test_backup_is_a_private_complete_copy(
    alembic_config: Config, database_url: str, tmp_path: Path
) -> None:
    assert run(CREATE).exit_code == 0
    copy = tmp_path / "copy.db"
    result = run(["backup", "--to", str(copy)])
    assert result.exit_code == 0, result.output
    assert copy.stat().st_mode & 0o777 == 0o600
    [user], actions = stored_users(f"sqlite+aiosqlite:///{copy}")
    assert (user.email, actions) == (EMAIL, ["user.created"])


def test_backup_never_overwrites(alembic_config: Config, tmp_path: Path) -> None:
    copy = tmp_path / "copy.db"
    copy.write_text("keep me")
    result = run(["backup", "--to", str(copy)])
    assert result.exit_code == 1
    assert "already exists" in result.output
    assert copy.read_text() == "keep me"
    assert run(["backup", "--to", str(tmp_path / "no" / "copy.db")]).exit_code == 1


def test_backup_needs_a_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for url in (f"sqlite+aiosqlite:///{tmp_path}/none.db", "sqlite+aiosqlite:///:memory:"):
        monkeypatch.setenv("ADMIN_DATABASE_URL", url)
        assert run(["backup", "--to", str(tmp_path / "copy.db")]).exit_code == 1
    assert not (tmp_path / "copy.db").exists()
