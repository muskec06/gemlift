# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Command line entry point."""

import json
from pathlib import Path
from typing import NoReturn

import typer

from gemlift import __version__
from gemlift.board import BoardProfile, list_profiles, load_profile
from gemlift.model import FetchError, fetch_model, load_manifest
from gemlift.model.manifest import missing_optional
from gemlift.onboard import doctor as onboard_doctor
from gemlift.schema import SchemaError

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Edge AI workflow for T3 Gemstone boards.")
board_app = typer.Typer(no_args_is_help=True, help="Board profiles.")
app.add_typer(board_app, name="board")
model_app = typer.Typer(no_args_is_help=True, help="Model manifests (gemlift.yaml).")
app.add_typer(model_app, name="model")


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
def doctor(
    board: str = typer.Option("", help="Board id; default: detected from the device tree."),
    as_json: bool = typer.Option(False, "--json", help="Print JSON."),
) -> None:
    """Report what this machine has against a board profile. Exit code 1 if something fails."""
    args = [*(["--board", board] if board else []), *(["--json"] if as_json else [])]
    raise typer.Exit(onboard_doctor.main(args))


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


@model_app.command("check")
def model_check(manifest: Path = typer.Argument(..., help="Path to gemlift.yaml.")) -> None:
    """Validate a manifest. Exit code 1 if something is missing or wrong."""
    try:
        model = load_manifest(manifest)
    except SchemaError as exc:
        _fail(exc)
    for note in missing_optional(model):
        typer.echo(f"note: {note}")
    typer.echo(f"{model.name}: manifest OK")


@model_app.command("fetch")
def model_fetch(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml."),
    models_dir: Path = typer.Option(Path("models"), help="Download folder."),
) -> None:
    """Download the model and verify its SHA256."""
    try:
        result = fetch_model(load_manifest(manifest), models_dir)
    except (SchemaError, FetchError) as exc:
        _fail(exc)
    typer.echo(f"{result.path}: {'downloaded, ' if result.downloaded else 'already there, '}SHA256 OK")
