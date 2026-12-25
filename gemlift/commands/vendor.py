# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""gemlift vendor: the vendor's tools on this PC."""

from pathlib import Path

import typer

from gemlift.backends import ToolchainError, backends, vendor_sets
from gemlift.commands.common import VENDOR_DIR, fail
from gemlift.model import FetchError
from gemlift.schema import SchemaError

vendor_app = typer.Typer(no_args_is_help=True, help="Pinned vendor tools, downloaded into vendor/.")


@vendor_app.command("status")
def vendor_status(vendor_dir: Path = VENDOR_DIR) -> None:
    """Show the pinned files and whether verified copies are here."""
    try:
        for vendor in vendor_sets():
            typer.echo(f"{vendor.list.backend} {vendor.list.release}: {vendor.list.license_note}")
            for file in vendor.list.files:
                typer.echo(f"  {vendor.state(file, vendor_dir):<13}{file.name}  ({file.purpose})")
    except SchemaError as exc:
        fail(exc)


@vendor_app.command("fetch")
def vendor_fetch(vendor_dir: Path = VENDOR_DIR) -> None:
    """Download the pinned files and verify them."""
    try:
        for vendor in vendor_sets():
            for file in vendor.list.files:
                done = "downloaded" if vendor.fetch(file, vendor_dir) else "already there"
                typer.echo(f"{file.name}: {done}, SHA256 OK")
    except (SchemaError, FetchError) as exc:
        fail(exc)


@vendor_app.command("record")
def vendor_record(vendor_dir: Path = VENDOR_DIR) -> None:
    """Maintainers: download files that have no recorded SHA256 and record it. The source is trusted this once."""
    try:
        for vendor in vendor_sets():
            for file in vendor.list.files:
                recorded = vendor.record(file, vendor_dir)
                typer.echo(f"{file.name}: {f'recorded {recorded}' if recorded else 'already recorded, kept'}")
            typer.echo(f"check and commit {vendor.hash_path}")
    except (SchemaError, FetchError) as exc:
        fail(exc)


@vendor_app.command("check")
def vendor_check(vendor_dir: Path = VENDOR_DIR) -> None:
    """Start the vendor tools in their container. Needs Docker; the first run builds the image."""
    try:
        for backend in backends():
            typer.echo(f"{backend.check_tools(vendor_dir)}: OK")
    except (SchemaError, FetchError, ToolchainError) as exc:
        fail(exc)
