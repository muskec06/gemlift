# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Command line entry point."""

import json
import re
import signal
import sys
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import NoReturn
from urllib.parse import unquote, urlparse

import typer

from gemlift import __version__, answers
from gemlift.accuracy import LabelError, read_yolo
from gemlift.agreement import AgreementError, measure_agreement, score_agreement
from gemlift.backends import CompileResult, Status, SupportReport, ToolchainError, backends, get_backend, vendor_sets
from gemlift.baseline import (
    CompareError,
    compare,
    comparison_text,
    load_baseline,
    load_report,
    passed,
    write_baseline,
)
from gemlift.board import BoardProfile, list_profiles, load_profile
from gemlift.compile import Compiled, compile_manifest, current_commit
from gemlift.deploy import DeployError, Remote, deploy
from gemlift.download import download, file_sha256
from gemlift.model import FetchError, ModelManifest, fetch_model, load_manifest
from gemlift.model.create import CreateError, Pixels, build_manifest, default_name, is_url, manifest_text
from gemlift.model.fetch import fetched_model
from gemlift.model.graph import Graph, GraphError, input_problems, read_graph
from gemlift.model.images import digest, fetch_images, image_paths, label_file
from gemlift.model.manifest import missing_optional
from gemlift.onboard import doctor as onboard_doctor
from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.package import PackageError, build, package_name
from gemlift.page import ANSWERS, model_page
from gemlift.remote_run import run_on_board
from gemlift.report import FILE as MEASUREMENTS
from gemlift.report import make_report, report_text, timing_measurements, write_report
from gemlift.schema import SchemaError
from gemlift.scoring import load_test, run_on_pc, score_on_pc, score_outputs, tile_outputs, tiles_of, with_tiles
from gemlift.tune import Trial, choose, try_settings

LOW_CORRELATION = 0.95
MANY_NODES = 5
"""More nodes left on the CPU for the same reason are counted, not listed."""
"""Below this `compile` warns (D-046)."""

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Edge AI workflow for T3 Gemstone boards.")
board_app = typer.Typer(no_args_is_help=True, help="Board profiles.")
app.add_typer(board_app, name="board")
model_app = typer.Typer(no_args_is_help=True, help="Model manifests (gemlift.yaml).")
app.add_typer(model_app, name="model")
vendor_app = typer.Typer(no_args_is_help=True, help="Pinned vendor tools, downloaded into vendor/.")
app.add_typer(vendor_app, name="vendor")


class Place(str, Enum):
    board = "board"
    emulation = "emulation"
    cpu = "cpu"


MIN_IMAGES = 10
VENDOR_DIR = typer.Option(Path("vendor"), help="Download folder.")


def _fail(error: Exception) -> NoReturn:
    typer.echo(f"error: {error}", err=True)
    raise typer.Exit(1)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"gemlift {__version__}")
        raise typer.Exit()


def _stopped(number: int, _: object) -> NoReturn:
    sys.exit(128 + number)


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_version, is_eager=True, help="Print version and exit."),
) -> None:
    """Edge AI workflow for T3 Gemstone boards."""
    # As an exception, so that a stopped gemlift also stops its container.
    signal.signal(signal.SIGTERM, _stopped)


@app.command()
def doctor(
    board: str = typer.Option("", help="Board id; default: detected from the device tree."),
    as_json: bool = typer.Option(False, "--json", help="Print JSON."),
) -> None:
    """Report what this machine has against a board profile. Exit code 1 if something fails."""
    args = [*(["--board", board] if board else []), *(["--json"] if as_json else [])]
    raise typer.Exit(onboard_doctor.main(args))


@app.command("compile")
def compile_command(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml."),
    random_calibration: int = typer.Option(
        0, min=0, help="Use this many random inputs, not the calibration set. For trying out, not for accuracy."
    ),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models."),
    vendor_dir: Path = typer.Option(Path("vendor"), help="Folder of fetched vendor tools."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Output folder."),
) -> None:
    """Compile the model for its board's accelerator. Needs Docker."""
    try:
        model = load_manifest(manifest)
        _checked_graph(manifest, model, models_dir)
        images: list[Path] = []
        if not random_calibration:
            if model.calibration_set is None:
                raise SchemaError(manifest, ["calibration_set: not set; set it or use --random-calibration N"])
            images = image_paths(manifest.parent / model.calibration_set, models_dir)
            if len(images) < MIN_IMAGES:
                typer.echo(f"note: {len(images)} calibration images; at least {MIN_IMAGES} are recommended")
        done = compile_manifest(model, images, random_calibration, models_dir, vendor_dir, artifacts_dir, _started)
    except (SchemaError, FetchError, GraphError, ToolchainError) as exc:
        _fail(exc)
    typer.echo(_compile_text(done))


@app.command("deploy")
def deploy_command(
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    host: str | None = typer.Option(None, help="Board address. Default: from the board profile."),
    user: str | None = typer.Option(None, help="User on the board. Default: from the board profile."),
) -> None:
    """Copy a compiled model to the board over SSH and verify it there."""
    try:
        remote = _remote(read_record(folder)["board"], host, user)
        sent = deploy(folder, remote)
    except (SchemaError, ArtifactError, DeployError) as exc:
        _fail(exc)
    typer.echo(f"{remote.user}@{remote.host}: {'deployed and verified' if sent else 'already there, files verified'}")


def _ask(remote: Remote) -> "Callable[[], str]":
    def ask() -> str:
        if not sys.stdin.isatty():
            raise DeployError(f"sudo on {remote.host} wants a password; start gemlift in a terminal")
        return str(typer.prompt(f"sudo password of {remote.user} on {remote.host}", hide_input=True))

    return ask


@app.command("run")
def run_command(
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    image: list[Path] = typer.Option([], help="Image to run on; repeat for more. Default: random input."),
    host: str | None = typer.Option(None, help="Board address. Default: from the board profile."),
    user: str | None = typer.Option(None, help="User on the board. Default: from the board profile."),
    sudo: bool = typer.Option(False, "--sudo", help="Run as root on the board; asks for the password there if needed."),
    out: Path = typer.Option(Path("out"), help="Outputs go to a new folder in here."),
) -> None:
    """Run a compiled model on the board and say where it ran. Deploys it first if needed."""
    target = _new_folder(out, folder)
    try:
        remote = _remote(read_record(folder)["board"], host, user)
        record = run_on_board(folder, remote, image, target, sudo, ask_password=_ask(remote))
    except (SchemaError, ArtifactError, DeployError, OSError) as exc:  # OSError: an unreadable image
        _fail(exc)
    nodes = record["node_runs"]
    typer.echo(f"ran on: {record['ran_on']} ({record['runs']} runs, {record['input']} input, {record['runtime']})")
    typer.echo(f"node runs: {nodes['accelerator']} accelerator, {nodes['cpu']} cpu")
    typer.echo(f"outputs: {target}")
    if record["ran_on"] == "cpu":
        typer.echo("error: the accelerator was not used", err=True)
        raise typer.Exit(1)


@app.command("try")
def try_command(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml; its section on the output is used."),
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    image: list[Path] = typer.Option(..., help="Image, or folder of images; repeat for more."),
    place: Place = typer.Option(Place.emulation, "--on", help="On this PC: emulation or cpu (needs Docker); or board."),
    draw: bool = typer.Option(False, "--draw", help="Also save copies of the images with what was found."),
    min_score: float = typer.Option(0.3, help="Detection: leave out boxes below this."),
    tiles: str | None = typer.Option(
        None, help="Detection: cut images into tiles, such as 2x1. Default: the manifest's."
    ),
    host: str | None = typer.Option(None, help="Board address. Default: from the board profile."),
    user: str | None = typer.Option(None, help="User on the board. Default: from the board profile."),
    sudo: bool = typer.Option(False, "--sudo", help="Run as root on the board; asks for the password there if needed."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models and label files."),
    vendor_dir: Path = typer.Option(Path("vendor"), help="Folder of fetched vendor tools."),
    out: Path = typer.Option(Path("out"), help="Outputs go to a new folder in here."),
) -> None:
    """Show what a compiled model says about images: objects, classes or regions, by name."""
    target = _new_folder(out, folder)
    try:
        model = with_tiles(load_manifest(manifest), tiles)
        record = answers.check(model, folder)
        names = answers.class_names(model, models_dir)
        images = [path for item in image for path in (image_paths(item, models_dir) if item.is_dir() else [item])]
        if place is Place.board:
            remote = _remote(record["board"], host, user)
            run = run_on_board(folder, remote, images, target, sudo, ask_password=_ask(remote), tiles=tiles_of(model))
        else:
            run = run_on_pc(folder, images, target, place.value, vendor_dir, tiles_of(model))
        typer.echo(f"ran on: {run['ran_on']}{'' if place is Place.board else ', on this PC'}")
        entries: list[dict[str, str]] = []
        for index, path in enumerate(images):
            drawing = target / f"{index:04d}-{path.stem}.boxes.png" if draw else None
            outputs = tile_outputs(target, index, tiles_of(model))
            text = answers.answer(model, record, names, outputs, path, min_score, drawing)
            typer.echo(f"{path.name}: {text}")
            picture = drawing if drawing and drawing.is_file() else path
            entries.append({"image": path.name, "answer": text, "picture": str(picture.resolve())})
        said = {"key": record["key"], "ran_on": run["ran_on"], "board": run["board"], "answers": entries}
        (target / ANSWERS).write_text(json.dumps(said, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (SchemaError, ArtifactError, DeployError, FetchError, ToolchainError, OSError, ValueError) as exc:
        _fail(exc)
    typer.echo(f"outputs: {target}")


@app.command("measure")
def measure_command(
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    image: Path | None = typer.Option(None, help="Image to run on. Default: random input."),
    runs: int = typer.Option(50, min=1, help="Timed runs."),
    warmup: int = typer.Option(5, min=0, help="Runs before them, not counted."),
    host: str | None = typer.Option(None, help="Board address. Default: from the board profile."),
    user: str | None = typer.Option(None, help="User on the board. Default: from the board profile."),
    sudo: bool = typer.Option(False, "--sudo", help="Run as root on the board; asks for the password there if needed."),
    out: Path = typer.Option(Path("out"), help="The report goes to a new folder in here."),
) -> None:
    """Measure latency and memory of a compiled model on the board."""
    target = _new_folder(out, folder)
    try:
        remote = _remote(read_record(folder)["board"], host, user)
        images = [image] if image else []
        record = run_on_board(
            folder, remote, images, target, sudo, repeat=runs, warmup=warmup, ask_password=_ask(remote)
        )
        input_id = digest(images) if images else "random"
        report = make_report(record, timing_measurements(record["timing"]), input_id, current_commit())
        path = write_report(report, target)
    except (SchemaError, ArtifactError, DeployError, OSError) as exc:
        _fail(exc)
    typer.echo(f"{report_text(report)}\nreport: {path}")
    if report.ran_on == "cpu":
        typer.echo("error: the accelerator was not used", err=True)
        raise typer.Exit(1)


@app.command("accuracy")
def accuracy_command(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml; its test_set is used."),
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    place: Place = typer.Option(Place.board, "--on", help="board, or on this PC: emulation or cpu (needs Docker)."),
    tiles: str | None = typer.Option(
        None, help="Detection: cut images into tiles, such as 2x1. Default: the manifest's."
    ),
    host: str | None = typer.Option(None, help="Board address. Default: from the board profile."),
    user: str | None = typer.Option(None, help="User on the board. Default: from the board profile."),
    sudo: bool = typer.Option(False, "--sudo", help="Run as root on the board; asks for the password there if needed."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models and images."),
    vendor_dir: Path = typer.Option(Path("vendor"), help="Folder of fetched vendor tools."),
    out: Path = typer.Option(Path("out"), help="Outputs and report go to a new folder in here."),
) -> None:
    """Accuracy on the manifest's labelled test set: mAP for boxes or joints, top-1 and top-5, or mean IoU."""
    target = _new_folder(out, folder)
    try:
        test = load_test(manifest, folder, models_dir, tiles)
        if place is Place.board:
            remote = _remote(test.record["board"], host, user)
            run = run_on_board(folder, remote, test.images, target, sudo, ask_password=_ask(remote), tiles=test.tiles)
        else:
            run = run_on_pc(folder, test.images, target, place.value, vendor_dir, test.tiles)
        report = make_report(run, score_outputs(test, target), test.input_id, current_commit())
        path = write_report(report, target)
    except (
        SchemaError,
        ArtifactError,
        DeployError,
        FetchError,
        ToolchainError,
        LabelError,
        OSError,
        ValueError,
    ) as exc:
        _fail(exc)
    typer.echo(f"{report_text(report)}\nreport: {path}")


@app.command("agreement")
def agreement_command(
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    images: Path = typer.Option(..., help="Folder of images, or a list (YAML) of fetched ones. Take 100 or more."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models and images."),
    vendor_dir: Path = typer.Option(Path("vendor"), help="Folder of fetched vendor tools."),
) -> None:
    """How often a compiled classification model gives the CPU's answer, in emulation on this PC."""
    try:
        result = measure_agreement(folder, image_paths(images, models_dir), vendor_dir)
    except (SchemaError, ArtifactError, ToolchainError, AgreementError, FetchError, OSError, ValueError) as exc:
        _fail(exc)
    typer.echo(f"{result.images} images, emulation on this PC against CPU:")
    typer.echo(f"  same best class: {result.best}")
    typer.echo(f"  CPU's best class among the emulation's best five: {result.best_five}")
    if result.images < 100:
        typer.echo("note: under 100 images the numbers can mislead")


def _tune_measure(
    path: Path, manifest: ModelManifest, images: Path | None, models_dir: Path, vendor_dir: Path
) -> Callable[[Path], tuple[float, str]] | None:
    """How `tune` scores a compiled model. Missing images or labels are reported here, before the long compiles."""
    source = images or (path.parent / manifest.test_set if manifest.test_set else None)
    if source and manifest.task == "classification":
        counted = image_paths(source, models_dir)
        return lambda folder: score_agreement(folder, counted, vendor_dir)
    if (manifest.detection or manifest.segmentation) and manifest.test_set:
        images_of_set = image_paths(labelled := path.parent / manifest.test_set, models_dir)
        if labelled.is_dir():
            if manifest.detection is None or manifest.detection.points:
                raise LabelError(f"{labelled}: this needs a list of images with COCO labels")
            read_yolo(labelled, images_of_set, len(manifest.detection.classes))
        else:
            label_file(labelled, models_dir)
        return lambda folder: score_on_pc(path, models_dir, vendor_dir, folder)
    return None


@app.command("tune")
def tune_command(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml; needs a calibration_set."),
    images: Path | None = typer.Option(
        None, help="Classification: folder or list of images to count answers on. Default: the test_set."
    ),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models and images."),
    vendor_dir: Path = typer.Option(Path("vendor"), help="Folder of fetched vendor tools."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Output folder."),
) -> None:
    """Compile with several settings and show which one keeps the CPU's answers best, in emulation on this PC."""
    try:
        model = load_manifest(manifest)
        _checked_graph(manifest, model, models_dir)
        if model.calibration_set is None:
            raise SchemaError(manifest, ["calibration_set: not set; tune needs typical images"])
        calibration = image_paths(manifest.parent / model.calibration_set, models_dir)
        measure = _tune_measure(manifest, model, images, models_dir, vendor_dir)
        trials: list[Trial] = []
        for trial in try_settings(model, calibration, measure, models_dir, vendor_dir, artifacts_dir, _started):
            typer.echo(f"{trial.name}: {trial.text}")
            trials.append(trial)
    except (
        SchemaError,
        FetchError,
        GraphError,
        ToolchainError,
        ArtifactError,
        AgreementError,
        LabelError,
        OSError,
        ValueError,
    ) as exc:
        _fail(exc)
    best = choose(trials)
    if best is None:
        typer.echo("error: no setting worked", err=True)
        raise typer.Exit(1)
    typer.echo(f"best: {best.name}")
    if best.options:
        typer.echo("set in gemlift.yaml, under compile:\n  options:")
        typer.echo("\n".join(f"    {key}: {value}" for key, value in best.options.items()))
    typer.echo("the settings differ in speed too; that can only be measured on the board")


@app.command("compare")
def compare_command(
    new: Path = typer.Argument(..., help=f"{MEASUREMENTS} written by 'measure' or 'accuracy'."),
    baseline: Path = typer.Argument(..., help="Baseline file."),
    create: bool = typer.Option(False, "--create", help="Make the new report the baseline; the file must not exist."),
) -> None:
    """Compare a report with a baseline. Exit code 1 if something got worse than allowed."""
    try:
        report = load_report(new)
        if create:
            if baseline.exists():
                raise CompareError(f"{baseline} exists; delete it yourself to replace it")
            write_baseline(report, baseline)
            typer.echo(f"{baseline}: written; the allowed changes are in its 'tolerance' section")
            return
        reference = load_baseline(baseline)
        rows = compare(report, reference)
    except (SchemaError, CompareError, OSError) as exc:
        _fail(exc)
    typer.echo(comparison_text(rows, report, reference))
    if not passed(rows):
        raise typer.Exit(1)


@app.command("page")
def page_command(
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    out: Path = typer.Option(Path("out"), help="Folder with the results of 'try', 'measure' and 'accuracy'."),
) -> None:
    """Write one HTML file about a compiled model: layers, measurements, answers. It contains the images of 'try'."""
    try:
        text = model_page(folder, out)
        name = read_record(folder)["name"]
        path = out / f"{name}-{folder.resolve().name}.html"
        out.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except (SchemaError, ArtifactError, OSError) as exc:
        _fail(exc)
    typer.echo(f"written: {path}")


@app.command("package")
def package_command(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml."),
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    version: str = typer.Option(..., help="Version of the package, for example 1.0.0."),
    maintainer: str = typer.Option(..., help="Written into the package: 'Name <e-mail>'."),
    out: Path = typer.Option(Path("out"), help="Output folder."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models and label files."),
) -> None:
    """Build a .deb with the compiled model and an application that finds objects or names what is on images."""
    try:
        model = load_manifest(manifest)
        path = build(model, folder, version, maintainer, out, models_dir)
    except (SchemaError, FetchError, ArtifactError, PackageError, OSError) as exc:
        _fail(exc)
    typer.echo(f"{path}: {path.stat().st_size / 1e6:.1f} MB")
    typer.echo(f"on the board: sudo apt install ./{path.name}, then {package_name(model.name)} --help")
    typer.echo(f"contains the model, license {model.source.license}: check it before you pass the package on")


def _new_folder(out: Path, artifact: Path) -> Path:
    return out / f"{artifact.resolve().parent.name}-{datetime.now():%Y%m%d-%H%M%S}"


def _remote(board: str, host: str | None, user: str | None) -> Remote:
    ssh = load_profile(board).ssh
    host = host or (ssh.host_hint if ssh else None)
    user = user or (ssh.user if ssh else None)
    if not host or not user:
        raise DeployError(f"board {board} has no default address; use --host and --user")
    return Remote(host, user)


def _started(log: Path) -> None:
    typer.echo(f"compiling, one minute to half an hour; the tools' messages: {log}", err=True)


def _compile_text(done: Compiled) -> str:
    result = CompileResult.model_validate(done.record["result"])
    on_cpu = result.nodes - result.offloaded
    lines = [
        f"{done.folder}: {'already compiled, files verified' if done.reused else 'compiled'}",
        f"{result.offloaded} of {result.nodes} nodes for the accelerator, {on_cpu} on the CPU "
        f"(subgraphs: {result.subgraphs})",
    ]
    reasons = Counter(node.reason for node in result.cpu_nodes)
    lines += [f"  cpu  {count} nodes: {reason}" for reason, count in reasons.items() if count > MANY_NODES]
    single = [node for node in result.cpu_nodes if reasons[node.reason] <= MANY_NODES]
    lines += [f"  cpu  {node.op} {node.name}: {node.reason}" for node in single]
    if result.offloaded == 0:
        lines.append("warning: nothing runs on the accelerator; this model will be as slow as without it")
    lines.append(f"emulation on this PC against CPU, {result.emulated_inputs} inputs:")
    if boxes := result.detections:
        lines.append(f"  {boxes.cpu_found} of {boxes.cpu} confident CPU boxes also in emulation")
        lines.append(f"  {boxes.emulated_found} of {boxes.emulated} confident emulation boxes also on the CPU")
    elif result.same_pixels is not None:
        lines.append(f"  same class for {result.same_pixels:.1%} of the pixels in the worst of them")
    else:
        for output in result.emulation:
            value = f"lowest correlation {output.correlation}" if output.same_shape else "different shape"
            lines.append(f"  output '{output.name}': {value}")
        if any((output.correlation or 0) < LOW_CORRELATION for output in result.emulation):
            lines.append(f"warning: under {LOW_CORRELATION}; the compiled model may be useless, check its answers")
            lines.append("  settings to try: 'Check the answers' in docs/en/own-model.md")
    if done.record["calibration"].startswith("random:"):
        lines.append(f"calibration {done.record['calibration']}: do not use these artifacts to judge accuracy")
    return "\n".join(lines)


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


class Task(str, Enum):
    classification = "classification"
    detection = "detection"
    segmentation = "segmentation"
    keypoint = "keypoint"
    other = "other"


class ColorOrder(str, Enum):
    rgb = "RGB"
    bgr = "BGR"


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
    task: Task = typer.Option(..., prompt="What does the model do", help="What the model does."),
    pixels: Pixels = typer.Option(
        ..., prompt="Pixel values the model was trained with", help="Normalization in training; ask the model's author."
    ),
    license_id: str = typer.Option(
        ..., "--license", prompt="License of the model file, for example Apache-2.0", help="SPDX id or short name."
    ),
    images: Path | None = typer.Option(None, help="Folder with 10 or more typical images, to calibrate with."),
    color_order: ColorOrder = typer.Option(ColorOrder.rgb, help="Order of the channels in training."),
    labels: str | None = typer.Option(None, help="Classification: file or https:// address, one class name a line."),
    labels_license: str | None = typer.Option(None, help="License of the label file."),
    size: str | None = typer.Option(None, help="WIDTHxHEIGHT, only for a model without a fixed size."),
    name: str | None = typer.Option(None, help="Default: made from the file name."),
    folder: Path = typer.Option(Path("."), help="Where to write gemlift.yaml."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models."),
) -> None:
    """Write gemlift.yaml for a model: reads name, shape, type and SHA256 from the file."""
    path = folder / "gemlift.yaml"
    name = name or default_name(model)
    try:
        if path.exists():
            raise CreateError(f"{path} exists; choose another --folder")
        wanted = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", size) if size else None
        if size and not wanted:
            raise CreateError(f"--size {size}: write it as WIDTHxHEIGHT, for example 640x480")
        if images is not None:
            image_paths(images, models_dir)
        if labels and (task is not Task.classification or not labels_license):
            raise CreateError("--labels is for --task classification and needs --labels-license")
        url, file = _local_copy(model, models_dir / name)
        label_file: dict[str, str] | None = None
        if labels and labels_license:
            label_url, label_path = _local_copy(labels, models_dir / name)
            label_file = {"url": label_url, "sha256": file_sha256(label_path), "license": labels_license}
        board = load_profile(onboard_doctor.default_board())
        data = build_manifest(
            file,
            url,
            name,
            task.value,
            license_id,
            pixels,
            color_order.value,
            (int(wanted[1]), int(wanted[2])) if wanted else None,
            images,
            folder,
            board.id,
            board.reference_env.edgeai_sdk,
            label_file,
        )
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(manifest_text(data), encoding="utf-8")
        try:
            manifest = load_manifest(path)
            fetch_model(manifest, models_dir)
            _checked_graph(path, manifest, models_dir)
        except (SchemaError, FetchError, GraphError):
            path.unlink()
            raise
    except (CreateError, SchemaError, FetchError, GraphError, OSError) as exc:
        _fail(exc)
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
        model = load_manifest(manifest)
        results = fetch_model(model, models_dir)
        sets = {"calibration set": model.calibration_set, "test set": model.test_set}
        fetched = {name: fetch_images(manifest.parent / path, models_dir) for name, path in sets.items() if path}
    except (SchemaError, FetchError) as exc:
        _fail(exc)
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
        graph = _checked_graph(manifest, model, models_dir)
    except (SchemaError, FetchError, GraphError) as exc:
        _fail(exc)
    report = get_backend(load_profile(model.target.board).accelerator.backend).support_report(graph)
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(_support_text(f"{model.name} on {model.target.board}", report))


def _checked_graph(path: Path, model: ModelManifest, models_dir: Path) -> Graph:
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


@vendor_app.command("status")
def vendor_status(vendor_dir: Path = VENDOR_DIR) -> None:
    """Show the pinned files and whether verified copies are here."""
    try:
        for vendor in vendor_sets():
            typer.echo(f"{vendor.list.backend} {vendor.list.release}: {vendor.list.license_note}")
            for file in vendor.list.files:
                typer.echo(f"  {vendor.state(file, vendor_dir):<13}{file.name}  ({file.purpose})")
    except SchemaError as exc:
        _fail(exc)


@vendor_app.command("fetch")
def vendor_fetch(vendor_dir: Path = VENDOR_DIR) -> None:
    """Download the pinned files and verify them."""
    try:
        for vendor in vendor_sets():
            for file in vendor.list.files:
                done = "downloaded" if vendor.fetch(file, vendor_dir) else "already there"
                typer.echo(f"{file.name}: {done}, SHA256 OK")
    except (SchemaError, FetchError) as exc:
        _fail(exc)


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
        _fail(exc)


@vendor_app.command("check")
def vendor_check(vendor_dir: Path = VENDOR_DIR) -> None:
    """Start the vendor tools in their container. Needs Docker; the first run builds the image."""
    try:
        for backend in backends():
            typer.echo(f"{backend.check_tools(vendor_dir)}: OK")
    except (SchemaError, FetchError, ToolchainError) as exc:
        _fail(exc)
