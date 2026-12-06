"""Command line: uv run phoenix-admin ..."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import RequestInfo
from app.auth import users
from app.auth.models import Role
from app.core import crypto
from app.core.config import Settings, load_settings
from app.core.database import Database, backup_sqlite

# Rich tracebacks can print local variables, which here may hold secrets.
cli = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_enable=False)

COMMAND_LINE = RequestInfo(user_agent="command line")
Email = Annotated[str, typer.Option(help="The account's email address.")]


def _fail(message: str) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(1)


def _settings() -> Settings:
    try:
        return load_settings()
    except ValidationError as error:
        raise _fail(f"Settings are incomplete (run this from admin-api/):\n{error}") from None


def _run(work: Callable[[AsyncSession], Awaitable[object]]) -> None:
    settings = _settings()
    crypto.configure(crypto.Keyring.from_settings(settings))

    async def main() -> None:
        database = Database(settings.database_url)
        try:
            async with database.sessions() as db:
                await work(db)
        finally:
            await database.dispose()

    try:
        asyncio.run(main())
    except ValueError as error:
        raise _fail(str(error)) from None
    except OperationalError:
        raise _fail("The database is not ready. Run: uv run alembic upgrade head") from None


@cli.callback()
def main() -> None:
    """Phoenix admin tools."""


@cli.command("generate-key")
def generate_key_command() -> None:
    """Print a new encryption key for ADMIN_DATA_KEYS."""
    typer.echo(crypto.generate_key())


@cli.command("backup")
def backup_command(
    to: Annotated[Path, typer.Option(help="The new backup file. It must not exist yet.")],
) -> None:
    """Copy the database into one file. The encryption keys are not in it."""
    try:
        backup_sqlite(_settings().database_url, to)
    except ValueError as error:
        raise _fail(str(error)) from None
    typer.echo(f"Backup written to {to}. It holds client details: keep it somewhere encrypted.")


@cli.command("create-user")
def create_user_command(
    email: Email,
    name: Annotated[str, typer.Option(help="Full name.")],
    role: Annotated[Role, typer.Option()],
) -> None:
    """Create an account. Asks for the password."""
    password = typer.prompt("Password", hide_input=True, confirmation_prompt=True)

    async def work(db: AsyncSession) -> None:
        await users.create_user(
            db, email=email, full_name=name, role=role, password=password, request=COMMAND_LINE
        )

    _run(work)
    typer.echo("Account created. An authenticator app is set up at the first sign-in.")


@cli.command("reset-mfa")
def reset_mfa_command(email: Email) -> None:
    """Remove an account's authenticator, recovery codes, sessions and trusted devices."""
    _run(lambda db: users.reset_mfa(db, email=email, request=COMMAND_LINE))
    typer.echo("Authenticator removed. It is set up again at the next sign-in.")


@cli.command("reset-password")
def reset_password_command(
    email: Email,
    temporary: Annotated[
        bool, typer.Option(help="Make the person choose a new password at their next sign-in.")
    ] = False,
) -> None:
    """Set a new password for an account. Asks for it."""
    password = typer.prompt("New password", hide_input=True, confirmation_prompt=True)
    _run(
        lambda db: users.reset_password(
            db, email=email, password=password, temporary=temporary, request=COMMAND_LINE
        )
    )
    typer.echo("Password changed. All sessions and trusted devices were signed out.")


@cli.command("disable-user")
def disable_user_command(email: Email) -> None:
    """Stop an account from signing in and end its sessions."""
    _run(lambda db: users.disable_user(db, email=email, request=COMMAND_LINE))
    typer.echo("Account disabled.")
