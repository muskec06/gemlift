# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""gemlift model: write, check and download manifests."""

import re
from enum import Enum
from pathlib import Path
from urllib.parse import unquote, urlparse

import typer

from gemlift.backends import Status, SupportReport, get_backend
from gemlift.board import load_profile
from gemlift.commands.common import checked_graph, fail
from gemlift.download import download, file_sha256
from gemlift.model import FetchError, fetch_model, load_manifest
from gemlift.model.create import (
    CreateError,
    Pixels,
    build_manifest,
    default_name,
    is_url,
    manifest_text,
    settings_like,
)
from gemlift.model.graph import GraphError
from gemlift.model.images import fetch_images, image_paths
from gemlift.model.manifest import missing_optional
from gemlift.onboard import doctor as onboard_doctor
from gemlift.schema import SchemaError

model_app = typer.Typer(no_args_is_help=True, help="Model manifests (gemlift.yaml).")


class Task(str, Enum):
    classification = "classification"
    detection = "detection"
    segmentation = "segmentation"
    keypoint = "keypoint"
    other = "other"


class ColorOrder(str, Enum):
    rgb = "RGB"
    bgr = "BGR"


def _ask(question: str, answers: type[Enum]) -> str:
    names = [str(answer.value) for answer in answers]
    while True:
        answer = str(typer.prompt(f"{question} ({', '.join(names)})"))
        if answer in names:
            return answer


def _local_copy(place: str, folder: Path) -> tuple[str, Path]:
    """(URL, local file) for a path or an https:// address, which is downloaded into `folder`."""
    if is_url(place):
        file = folder / Path(unquote(urlparse(place).path)).name
        download(place, file, None)
        return place, file
    file = Path(place).resolve()
    if not file.is_file():
        raise CreateError(f"{place}: no such file")
    return file.as_uri(), file


@model_app.command("init")
def model_init(
    model: str = typer.Argument(..., help="An .onnx file, or its https:// address."),
    like: Path | None = typer.Option(
        None, help="Manifest of the model yours was trained from: takes over everything but its files and classes."
    ),
    task: Task | None = typer.Option(None, help="What the model does. Asked for without --like."),
    pixels: Pixels | None = typer.Option(
        None, help="Normalization in training; ask the model's author. Asked for without --like."
    ),
    license_id: str | None = typer.Option(
        None, "--license", help="License of the model file: SPDX id or short name. Asked for if left out."
    ),
    images: Path | None = typer.Option(None, help="Folder with 10 or more typical images, to calibrate with."),
    test_images: Path | None = typer.Option(
        None, help="Folder to measure accuracy with; a classification model needs one folder per class in it."
    ),
    color_order: ColorOrder | None = typer.Option(
        None, help="Order of the channels in training: RGB, unless you say otherwise."
    ),
    labels: str | None = typer.Option(None, help="File or https:// address, one class name a line."),
    labels_license: str | None = typer.Option(None, help="License of the label file; for classification."),
    size: str | None = typer.Option(None, help="WIDTHxHEIGHT, only for a model without a fixed size."),
    name: str | None = typer.Option(None, help="Default: made from the file name."),
    folder: Path = typer.Option(Path("."), help="Where to write gemlift.yaml."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models."),
) -> None:
    """Write gemlift.yaml for a model: reads name, shape, type and SHA256 from the file."""
    path = folder / "gemlift.yaml"
    name = name or default_name(model)
    if like is not None and (task or pixels or color_order or size):
        fail(CreateError("--like already says what --task, --pixels, --color-order and --size say"))
    if like is None:
        task = task or Task(_ask("What does the model do", Task))
        pixels = pixels or Pixels(_ask("Pixel values the model was trained with", Pixels))
    license_id = license_id or str(typer.prompt("License of the model file, for example Apache-2.0"))
    try:
        if path.exists():
            raise CreateError(f"{path} exists; choose another --folder")
        wanted = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", size) if size else None
        if size and not wanted:
            raise CreateError(f"--size {size}: write it as WIDTHxHEIGHT, for example 640x480")
        if images is not None:
            image_paths(images, models_dir)
        if test_images is not None:
            image_paths(test_images, models_dir)
        if labels and like is None and task is not Task.classification:
            raise CreateError("--labels is for --task classification or --like")
        url, file = _local_copy(model, models_dir / name)
        label_file: dict[str, str] | None = None
        names: list[str] | None = None
        label_url, label_path = _local_copy(labels, models_dir / name) if labels else ("", Path())
        if labels:
            names = [line.strip() for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        settings = settings_like(like, names) if like else None
        kind: str = settings["task"] if settings else task.value if task else ""
        if labels and kind == "classification":
            if not labels_license:
                raise CreateError("--labels needs --labels-license")
            label_file = {"url": label_url, "sha256": file_sha256(label_path), "license": labels_license}
        board = load_profile(onboard_doctor.default_board())
        data = build_manifest(
            file,
            url,
            name,
            kind,
            license_id,
            pixels or Pixels.raw,
            (color_order or ColorOrder.rgb).value,
            (int(wanted[1]), int(wanted[2])) if wanted else None,
            images,
            folder,
            board.id,
            board.reference_env.edgeai_sdk,
            label_file,
            test_images,
            settings,
        )
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(manifest_text(data), encoding="utf-8")
        try:
            manifest = load_manifest(path)
            fetch_model(manifest, models_dir)
            checked_graph(path, manifest, models_dir)
        except (SchemaError, FetchError, GraphError):
            path.unlink()
            raise
    except (CreateError, SchemaError, FetchError, GraphError, OSError) as exc:
        fail(exc)
    typer.echo(f"{path}: written; input '{manifest.input.name}' {list(manifest.input.shape)} {manifest.input.dtype}")
    if images is None:
        typer.echo("note: no --images; compile needs a calibration_set, or --random-calibration 3 for a first try")
    typer.echo(f"next: gemlift model support {path}, then gemlift compile {path}")


@model_app.command("check")
def model_check(manifest: Path = typer.Argument(..., help="Path to gemlift.yaml.")) -> None:
    """Validate a manifest. Exit code 1 if something is missing or wrong."""
    try:
        model = load_manifest(manifest)
    except SchemaError as exc:
        fail(exc)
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
        model = load_manifest(manifest)
        results = fetch_model(model, models_dir)
        sets = {"calibration set": model.calibration_set, "test set": model.test_set}
        fetched = {name: fetch_images(manifest.parent / path, models_dir) for name, path in sets.items() if path}
    except (SchemaError, FetchError) as exc:
        fail(exc)
    for result in results:
        typer.echo(f"{result.path}: {'downloaded, ' if result.downloaded else 'already there, '}SHA256 OK")
    for name, (count, downloaded) in fetched.items():
        typer.echo(f"{name}: {count} images, {downloaded} files downloaded")


@model_app.command("support")
def model_support(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml."),
    models_dir: Path = typer.Option(Path("models"), help="Download folder."),
    as_json: bool = typer.Option(False, "--json", help="Print every node as JSON."),
) -> None:
    """Which operators are expected on the accelerator, before compiling."""
    try:
        model = load_manifest(manifest)
        graph = checked_graph(manifest, model, models_dir)
    except (SchemaError, FetchError, GraphError) as exc:
        fail(exc)
    report = get_backend(load_profile(model.target.board).accelerator.backend).support_report(graph)
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(_support_text(f"{model.name} on {model.target.board}", report))


def _support_text(title: str, report: SupportReport) -> str:
    counts = ", ".join(f"{report.count(status)} {status.value}" for status in Status)
    lines = [
        f"{title} ({report.backend} {report.release}): expected, not verified",
        f"{len(report.nodes)} nodes: {counts}",
    ]
    lines.append("operators: " + ", ".join(f"{op} {count}" for op, count in report.operators()))
    for status, op, reason, names in report.groups():
        lines.append(f"{status.value:<9} {op} x{len(names)}: {reason}")
        lines.append(f"          {', '.join(names)}")
    return "\n".join(lines)
