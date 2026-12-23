# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Command line entry point."""

import typer

from gemlift import __version__

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Edge AI workflow for T3 Gemstone boards.")


def _version(value: bool) -> None:
    if value:
        typer.echo(f"gemlift {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_version, is_eager=True, help="Print version and exit."),
) -> None:
    """Edge AI workflow for T3 Gemstone boards."""


@app.command()
def doctor() -> None:
    """Report whether this machine can run gemlift (implemented in phase 0)."""
    typer.echo("doctor: not implemented yet")
