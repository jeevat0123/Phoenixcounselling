"""Command line: uv run phoenix-admin ..."""

import typer

from app.core.crypto import generate_key

# Rich tracebacks can print local variables, which here may hold secrets.
cli = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_enable=False)


@cli.callback()
def main() -> None:
    """Phoenix admin tools."""


@cli.command("generate-key")
def generate_key_command() -> None:
    """Print a new encryption key for ADMIN_DATA_KEYS."""
    typer.echo(generate_key())
