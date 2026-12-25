# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Command line entry point."""

import json
import signal
import sys
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import NoReturn, Optional

import typer

from gemlift import __version__
from gemlift.accuracy import LabelError
from gemlift.agreement import AgreementError, measure_agreement, score_agreement
from gemlift.backends import CompileResult, ToolchainError
from gemlift.baseline import (
    CompareError,
    compare,
    comparison_text,
    load_baseline,
    load_report,
    passed,
    write_baseline,
)
from gemlift.board import load_profile
from gemlift.commands.board import board_app
from gemlift.commands.common import checked_graph, fail
from gemlift.commands.model import model_app
from gemlift.commands.vendor import vendor_app
from gemlift.compile import Compiled, compile_manifest, current_commit
from gemlift.deploy import DeployError, Remote, deploy
from gemlift.model import FetchError, ModelManifest, load_manifest
from gemlift.model.graph import GraphError
from gemlift.model.images import digest, image_paths
from gemlift.onboard import doctor as onboard_doctor
from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.package import PackageError, build
from gemlift.page import ANSWERS, model_page
from gemlift.remote_run import run_on_board
from gemlift.report import FILE as MEASUREMENTS
from gemlift.report import make_report, report_text, timing_measurements, write_report
from gemlift.schema import SchemaError
from gemlift.scoring import load_test, run_on_pc, score_on_pc, score_outputs, tile_outputs, tiles_of, with_tiles
from gemlift.tasks import find_task, task_of
from gemlift.tune import Trial, choose, try_settings

LOW_CORRELATION = 0.95
"""Below this `compile` warns (D-046)."""
MANY_NODES = 5
"""More nodes left on the CPU for the same reason are counted, not listed."""

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Edge AI workflow for T3 Gemstone boards.")
app.add_typer(board_app, name="board")
app.add_typer(model_app, name="model")
app.add_typer(vendor_app, name="vendor")


class Place(str, Enum):
    board = "board"
    emulation = "emulation"
    cpu = "cpu"


MIN_IMAGES = 10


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
        checked_graph(manifest, model, models_dir)
        images: list[Path] = []
        if not random_calibration:
            if model.calibration_set is None:
                raise SchemaError(manifest, ["calibration_set: not set; set it or use --random-calibration N"])
            images = image_paths(manifest.parent / model.calibration_set, models_dir)
            if len(images) < MIN_IMAGES:
                typer.echo(f"note: {len(images)} calibration images; at least {MIN_IMAGES} are recommended")
        done = compile_manifest(model, images, random_calibration, models_dir, vendor_dir, artifacts_dir, _started)
    except (SchemaError, FetchError, GraphError, ToolchainError) as exc:
        fail(exc)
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
        fail(exc)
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
        fail(exc)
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
        task, record = task_of(model), read_record(folder)
        if record["model_sha256"] != model.source.sha256:
            raise ArtifactError(f"{folder} was not made from the model of this manifest")
        names = task.class_names(model, models_dir)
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
            text = task.answer(model, record, names, outputs, path, min_score, drawing)
            typer.echo(f"{path.name}: {text}")
            picture = drawing if drawing and drawing.is_file() else path
            entries.append({"image": path.name, "answer": text, "picture": str(picture.resolve())})
        said = {"key": record["key"], "ran_on": run["ran_on"], "board": run["board"], "answers": entries}
        (target / ANSWERS).write_text(json.dumps(said, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (SchemaError, ArtifactError, DeployError, FetchError, ToolchainError, OSError, ValueError) as exc:
        fail(exc)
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
        fail(exc)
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
        fail(exc)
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
        fail(exc)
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
    if manifest.test_set and (task := find_task(manifest)):
        labelled = path.parent / manifest.test_set
        task.read_labels(manifest, labelled, image_paths(labelled, models_dir), models_dir)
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
        checked_graph(manifest, model, models_dir)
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
        fail(exc)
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
        fail(exc)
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
        fail(exc)
    typer.echo(f"written: {path}")


@app.command("package")
def package_command(
    manifest: Path = typer.Argument(..., help="Path to gemlift.yaml."),
    folder: Path = typer.Argument(..., help="Compiled model: artifacts/<name>/<key>, as printed by 'compile'."),
    version: str = typer.Option(..., help="Version of the package, for example 1.0.0."),
    maintainer: str = typer.Option(..., help="Written into the package: 'Name <e-mail>'."),
    then: Optional[tuple[Path, Path]] = typer.Option(  # noqa: UP045
        None,
        metavar="GEMLIFT.YAML FOLDER",
        help="A second, compiled classification model that names each object the first one finds.",
    ),
    out: Path = typer.Option(Path("out"), help="Output folder."),
    models_dir: Path = typer.Option(Path("models"), help="Folder of fetched models and label files."),
) -> None:
    """Build a .deb with the compiled model and an application that finds objects or names what is on images."""
    try:
        model = load_manifest(manifest)
        second = (load_manifest(then[0]), then[1]) if then else None
        path = build(model, folder, version, maintainer, out, models_dir, second)
    except (SchemaError, FetchError, ArtifactError, PackageError, OSError) as exc:
        fail(exc)
    typer.echo(f"{path}: {path.stat().st_size / 1e6:.1f} MB")
    typer.echo(f"on the board: sudo apt install ./{path.name}, then {path.name.partition('_')[0]} --help")
    for item in (model, *([second[0]] if second else [])):
        typer.echo(f"contains {item.name}, license {item.source.license}: check it before you pass the package on")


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
