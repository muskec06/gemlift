# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What several commands use."""

from pathlib import Path
from typing import NoReturn

import typer

from gemlift.backends import get_backend
from gemlift.board import load_profile
from gemlift.model import ModelManifest
from gemlift.model.fetch import fetched_model
from gemlift.model.graph import Graph, input_problems, read_graph
from gemlift.schema import SchemaError

VENDOR_DIR = typer.Option(Path("vendor"), help="Download folder.")


def fail(error: Exception) -> NoReturn:
    typer.echo(f"error: {error}", err=True)
    raise typer.Exit(1)


def checked_graph(path: Path, model: ModelManifest, models_dir: Path) -> Graph:
    """The model's graph, if it fits the manifest and the vendor tools can read it."""
    graph = read_graph(fetched_model(model, models_dir))
    problems = input_problems(model.input, graph)
    newest = get_backend(load_profile(model.target.board).accelerator.backend).newest_opset
    if graph.opset > newest:
        problems.append(
            f"model: opset {graph.opset}, the vendor tools read up to {newest}; export with opset_version=18"
        )
    if problems:
        raise SchemaError(path, problems)
    return graph
