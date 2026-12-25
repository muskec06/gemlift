# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Show what is near and what is far, on the board. Installed by `gemlift package`."""

import argparse
import base64
import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from gemlift.apps import shell, video
from gemlift.depthmap import colors, levels, nearest_text, ninths, read_nearness

RESULT = "depth.jsonl"
VIDEO_WIDTH = 256


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--draw", action="store_true", help="also save the images as colors, bright is near")
    parser.add_argument("--maps", action="store_true", help="also save gray PNG files, 0 far to 255 near")
    parser.add_argument("--web", type=int, metavar="PORT", help="show a video or camera in the browser, for everyone")
    parser.add_argument("--seconds", type=float, help="stop a video or camera after this time")


def _read(
    outputs: Any,
    image: Any,
    record: "dict[str, Any]",
    settings: shell.Settings,
    options: argparse.Namespace,
    grid: "tuple[int, int] | None" = None,
) -> Any:
    letterbox = record["preprocessing"]["resize"] == "letterbox"
    shape = record["input"]["shape"]
    return levels(read_nearness(outputs[0], settings["larger"], image.size, shape, letterbox, grid))


def _answer(path: Path, level: Any, settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    if options.draw:
        draw(level, options.out / f"{path.stem}.depth{path.suffix}")
    if options.maps:
        importlib.import_module("PIL.Image").fromarray(level).save(options.out / f"{path.stem}.near.png")
    near = ninths(level)
    return shell.Answer({"near": near}, nearest_text(near))


def draw(level: Any, target: Path) -> None:
    image = importlib.import_module("PIL.Image").fromarray(level)
    image.putpalette([value for color in colors() for value in color])
    image.convert("RGB").save(target)


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    if options.draw or options.maps:
        raise ValueError("--draw and --maps are for images; watch a video with --web 8080")
    latest: list[Any] = []
    shades = colors()

    def read(outputs: "list[Any]", image: Any) -> "dict[str, Any]":
        grid = VIDEO_WIDTH, max(1, round(VIDEO_WIDTH * image.height / image.width))
        latest[:] = [_read(outputs, image, record, settings, options, grid)]
        return {"near": ninths(latest[0])}

    def shown() -> "dict[str, Any]":
        height, width = latest[0].shape
        data = base64.b64encode(latest[0].tobytes()).decode()
        text = nearest_text(ninths(latest[0]))
        return {"map": {"width": width, "height": height, "data": data}, "colors": shades, "text": text}

    done = video.watch(str(options.images), record, options, read, say, shown, result=RESULT)
    return f"{done.frames} frames, {done.per_second:.1f} per second\nwritten: {options.out / RESULT}\n"


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    app = shell.App("Show what is near and what is far.", sources, "depth.json", _add_options, _read, _answer, _watch)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
