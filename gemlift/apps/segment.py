# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Say what each pixel of images or of a video belongs to, on the board. Installed by `gemlift package`."""

import argparse
import base64
import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from gemlift.apps import shell, video
from gemlift.classmap import palette, read_class_map, shares
from gemlift.preprocess import open_upright

RESULT = "segments.jsonl"
VIDEO_WIDTH = 160
"""Videos: the map is looked at with so many pixels across; plenty to see and to count shares."""


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--draw", action="store_true", help="also save copies of the images, colored by class")
    parser.add_argument("--maps", action="store_true", help="also save the class number of each pixel as PNG")
    parser.add_argument("--web", type=int, metavar="PORT", help="show a video or camera in the browser, for everyone")
    parser.add_argument("--seconds", type=float, help="stop a video or camera after this time")


def _read(
    outputs: Any,
    size: "tuple[int, int]",
    record: "dict[str, Any]",
    settings: shell.Settings,
    options: argparse.Namespace,
    grid: "tuple[int, int] | None" = None,
) -> Any:
    letterbox = record["preprocessing"]["resize"] == "letterbox"
    return read_class_map(outputs[0], size, record["input"]["shape"], letterbox, grid)


def _answer(path: Path, classes: Any, settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    names: list[str] = settings["classes"]
    found = shares(classes, names)
    if options.draw:
        draw(path, classes, names, options.out / f"{path.stem}.classes{path.suffix}")
    if options.maps:
        importlib.import_module("PIL.Image").fromarray(classes).save(options.out / f"{path.stem}.map.png")
    return shell.Answer({"shares": found}, answer_text(found))


def answer_text(found: "dict[str, float]") -> str:
    return ", ".join(f"{name} {share:.1%}" for name, share in found.items()) or "only background"


def draw(path: Path, classes: Any, names: "list[str]", target: Path) -> None:
    pillow: Any = importlib.import_module("PIL.Image")
    image = open_upright(str(path)).convert("RGB")
    colors = palette(len(names))
    layer = pillow.fromarray(classes)
    layer.putpalette([value for color in colors for value in color])
    mixed = pillow.blend(image, layer.convert("RGB"), 0.6)
    mixed.paste(image, (0, 0), pillow.fromarray((classes == 0).astype("uint8") * 255))
    pen = importlib.import_module("PIL.ImageDraw").Draw(mixed)
    font = importlib.import_module("PIL.ImageFont").load_default()
    top = 4
    for name, share in shares(classes, names).items():
        text = f"{name} {share:.1%}"
        width, height = font.getmask(text).size  # textbbox fails with Pillow 9.0 and this font
        pen.rectangle((4, top, 24 + width, top + height + 6), fill=(0, 0, 0))
        pen.rectangle((7, top + 3, 16, top + height + 3), fill=colors[names.index(name)])
        pen.text((20, top + 1), text, fill=(255, 255, 255), font=font)
        top += height + 8
    mixed.save(target)


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    if options.draw or options.maps:
        raise ValueError("--draw and --maps are for images; watch a video with --web 8080")
    names: list[str] = settings["classes"]
    latest: list[Any] = []

    def read(outputs: "list[Any]", size: "tuple[int, int]") -> "dict[str, Any]":
        grid = VIDEO_WIDTH, max(1, round(VIDEO_WIDTH * size[1] / size[0]))
        latest[:] = [_read(outputs, size, record, settings, options, grid)]
        return {"shares": shares(latest[0], names)}

    def shown() -> "dict[str, Any]":
        height, width = latest[0].shape
        data = base64.b64encode(latest[0].tobytes()).decode()
        return {
            "map": {"width": width, "height": height, "data": data},
            "classes": names,
            "colors": palette(len(names)),
        }

    done = video.watch(str(options.images), record, options, read, say, shown, result=RESULT)
    return f"{done.frames} frames, {done.per_second:.1f} per second\nwritten: {options.out / RESULT}\n"


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    app = shell.App("Say what each pixel belongs to.", sources, "segments.json", _add_options, _read, _answer, _watch)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
