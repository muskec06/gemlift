# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Command line entry point."""

import json
from typing import NoReturn

import typer

from gemlift import __version__
from gemlift.board import BoardProfile, list_profiles, load_profile
from gemlift.schema import SchemaError

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Edge AI workflow for T3 Gemstone boards.")
board_app = typer.Typer(no_args_is_help=True, help="Board profiles.")
app.add_typer(board_app, name="board")


def _fail(error: Exception) -> NoReturn:
    typer.echo(f"error: {error}", err=True)
    raise typer.Exit(1)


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


@board_app.command("list")
def board_list() -> None:
    """List the known boards."""
    try:
        profiles = list_profiles()
    except SchemaError as exc:
        _fail(exc)
    for profile in profiles:
        typer.echo(f"{profile.id}  {profile.name}  ({profile.soc})")


@board_app.command("show")
def board_show(
    board_id: str = typer.Argument(..., help="Board id, see 'gemlift board list'."),
    as_json: bool = typer.Option(False, "--json", help="Print the full profile as JSON."),
) -> None:
    """Show one board profile."""
    try:
        profile = load_profile(board_id)
    except SchemaError as exc:
        _fail(exc)
    if as_json:
        typer.echo(json.dumps(profile.model_dump(), indent=2))
    else:
        typer.echo(_profile_text(profile))


def _profile_text(profile: BoardProfile) -> str:
    env = profile.reference_env
    rows = [
        ("id", profile.id),
        ("name", profile.name),
        ("soc", profile.soc),
        ("cpu", profile.cpu),
        ("accelerator", f"{profile.accelerator.device} (backend: {profile.accelerator.backend})"),
        ("ram", f"{profile.ram_gb:g} GB"),
        ("reference", f"{env.os}, Python {env.python}, Edge AI SDK {env.edgeai_sdk}"),
    ]
    if profile.ssh:
        rows.append(("ssh", f"{profile.ssh.user}@{profile.ssh.host_hint or '<host>'}"))
    if profile.confirm:
        rows.append(("unconfirmed", ", ".join(profile.confirm)))
    return "\n".join(f"{key + ':':<13}{value}" for key, value in rows)
