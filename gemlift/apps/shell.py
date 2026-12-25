# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What the applications installed by `gemlift package` share: images in, a JSON file and a summary out."""

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from gemlift.apps.video import is_video
from gemlift.onboard.artifact import read_record
from gemlift.onboard.doctor import detect_board
from gemlift.onboard.run import load_runtime, placement
from gemlift.preprocess import open_upright, prepare
from gemlift.tiles import WHOLE, Tiles, cut

SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}
SETTINGS = "app.json"
LOG = "log.txt"

Settings = dict[str, Any]


class Answer(NamedTuple):
    fields: "dict[str, Any]"
    """Goes into the JSON file, next to the image's name."""
    text: str


def find_images(source: Path, options: argparse.Namespace) -> "list[Path]":
    return sorted(p for p in source.iterdir() if p.suffix.lower() in SUFFIXES) if source.is_dir() else [source]


class App(NamedTuple):
    description: str
    sources: str
    result: str
    """Name of the JSON file; the default output folder has the same name."""
    add_options: Callable[[argparse.ArgumentParser], Any]
    read: "Callable[[Any, Any, dict[str, Any], Settings, argparse.Namespace], Any]"
    """(outputs per tile, the Pillow image, the artifact's record, settings, options) -> what is on the image."""
    answer: "Callable[[Path, Any, Settings, argparse.Namespace], Answer]"
    """(image, what is on it, settings, options). May write more files into options.out."""
    watch: "Callable[[dict[str, Any], Settings, argparse.Namespace, Callable[[str], object]], str] | None" = None
    """For sources that are no images: (record, settings, options, print) -> the summary. None: images only."""
    tiles: Callable[[Settings, argparse.Namespace], Tiles] = lambda settings, options: WHOLE
    about: "Callable[[Any, argparse.Namespace], Answer]" = lambda image, options: Answer({}, "")
    """(first image, options) -> what else the result says at its top, and the summary after 'ran on'."""
    judge: "Callable[[list[Any], dict[str, Any], Settings, argparse.Namespace], tuple[list[Any], str]]" = (
        lambda seen, record, settings, options: (seen, "")
    )
    """(what `read` gave for all images, record, settings, options) -> the same for `answer`, and a line to say."""
    find: "Callable[[Path, argparse.Namespace], list[Path]]" = find_images


def main(app: App, argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=app.description)
    parser.add_argument("images", type=Path, help=app.sources)
    folder = Path(app.result).stem
    parser.add_argument(
        "--out", type=Path, default=Path(folder), help=f"folder for {app.result} (default: %(default)s)"
    )
    app.add_options(parser)
    parser.add_argument("--package", type=Path, required=True, help=argparse.SUPPRESS)  # set by the start script
    options = parser.parse_args(argv)
    created = not options.out.exists()  # a folder that was there keeps its owners
    say = _own_output(options.out)
    source: Path = options.images
    try:
        images = app.find(source, options)
        if app.watch is not None and is_video(str(source)):
            record, settings = read_record(options.package / "model"), _settings(options.package)
            say.write(app.watch(record, settings, options, say.write))
            return 0
        if not images:
            raise ValueError(f"{source}: no images ({', '.join(sorted(SUFFIXES))})")
        settings = _settings(options.package)
        record = read_record(options.package / "model")
        ran_on, more, seen = _run(app, record, settings, options, images)
        seen, note = app.judge(seen, record, settings, options)
        answers = [app.answer(path, item, settings, options) for path, item in zip(images, seen, strict=True)]
        entries = [{"file": path.name, **answer.fields} for path, answer in zip(images, answers, strict=True)]
        result = {"model": record["name"], "ran_on": ran_on, **more.fields, "images": entries}
        (options.out / app.result).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except Exception as exc:  # the vendor runtime raises many types; users need the reason, not a traceback
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        if created:
            _give_to_caller(options.out)
    say.write(f"ran on: {ran_on}\n{more.text}")
    for path, answer in zip(images, answers, strict=True):
        say.write(f"{path.name}: {answer.text}\n")
    say.write(f"{note}written: {options.out / app.result}\n")
    say.close()
    return 0


def _run(
    app: App, record: "dict[str, Any]", settings: Settings, options: argparse.Namespace, images: "list[Path]"
) -> "tuple[str, Answer, list[Any]]":
    spec = record["input"]
    board = detect_board()
    parts: list[dict[str, float]] = []
    seen: list[Any] = []
    more = Answer({}, "")
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        session = load_runtime(record["board"]).Session(options.package / "model", Path(work))
        for path in images:
            image = open_upright(str(path))
            outputs: list[Any] = []
            for part in cut(image, app.tiles(settings, options)):
                output, milliseconds = session.run({spec["name"]: prepare(part, spec, record["preprocessing"])})
                outputs.append(output)
                parts.append(milliseconds)
            more = more if seen else app.about(image, options)
            seen.append(app.read(outputs, image, record, settings, options))
        nodes = session.close()
    return placement(record["result"]["subgraphs"], parts, nodes, board is not None), more, seen


def _settings(package: Path) -> Settings:
    settings: Settings = json.loads((package / SETTINGS).read_text(encoding="utf-8"))
    return settings


def _own_output(out: Path) -> Any:
    """The vendor libraries print to standard output until the process ends: send that to a log, return the real one."""
    out.mkdir(parents=True, exist_ok=True)
    real = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    with (out / LOG).open("wb") as log:
        os.dup2(log.fileno(), 1)
    return real


def _give_to_caller(out: Path) -> None:
    """Started with sudo, the results would belong to root and the user could not delete them."""
    if os.geteuid() == 0 and os.environ.get("SUDO_UID", "").isdigit() and os.environ.get("SUDO_GID", "").isdigit():
        for path in (out, *out.iterdir()):
            os.chown(path, int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]), follow_symlinks=False)
