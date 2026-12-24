# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Find objects in images, a video or what a camera sees, on the board. Installed by `gemlift package`."""

import argparse
import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from gemlift.apps import shell, video
from gemlift.boxes import Found, read_boxes
from gemlift.preprocess import open_upright


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--draw", action="store_true", help="also save copies of the images with the boxes")
    parser.add_argument("--min-score", type=float, default=0.3, help="leave out boxes below this, default: 0.3")

    parser.add_argument("--web", type=int, metavar="PORT", help="show a video or camera in the browser, for everyone")
    parser.add_argument("--seconds", type=float, help="stop a video or camera after this time")


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    def objects(outputs: Any, size: "tuple[int, int]") -> "list[dict[str, Any]]":
        return [_as_json(item, settings["classes"]) for item in _read(outputs, size, record, settings, options)]

    if options.draw:
        raise ValueError("--draw is for images; watch a video with --web 8080")
    done = video.watch(str(options.images), record, options, objects, say)
    return f"{done.frames} frames, {done.per_second:.1f} per second\nwritten: {options.out / video.RESULT}\n"


def _read(
    outputs: Any,
    size: "tuple[int, int]",
    record: "dict[str, Any]",
    settings: shell.Settings,
    options: argparse.Namespace,
) -> "list[Found]":
    letterbox = record["preprocessing"]["resize"] == "letterbox"
    found = read_boxes(settings["format"], outputs, size, record["input"]["shape"], letterbox, settings["nms_iou"])
    return [item for item in found if item.score >= options.min_score]


def _answer(path: Path, found: "list[Found]", settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    names: list[str] = settings["classes"]
    if options.draw:
        draw(path, found, names, options.out / f"{path.stem}.boxes{path.suffix}")
    return shell.Answer({"objects": [_as_json(item, names) for item in found]}, answer_text(found, names))


def answer_text(found: "list[Found]", names: "list[str]") -> str:
    return ", ".join(f"{class_name(item.box.label, names)} {item.score:.2f}" for item in found) or "nothing"


def class_name(label: int, names: "list[str]") -> str:
    return names[label] if label < len(names) else f"class {label}"


def _as_json(item: Found, names: "list[str]") -> "dict[str, Any]":
    box = [round(value, 1) for value in item.box[:4]]
    return {"class": class_name(item.box.label, names), "score": round(item.score, 3), "box": box}


def draw(path: Path, found: "list[Found]", names: "list[str]", target: Path) -> None:
    drawing: Any = importlib.import_module("PIL.ImageDraw")
    image = open_upright(str(path)).convert("RGB")
    pen, font = drawing.Draw(image), importlib.import_module("PIL.ImageFont").load_default()
    for item in found:
        pen.rectangle(item.box[:4], outline=(255, 64, 0), width=3)
        text, corner = f"{class_name(item.box.label, names)} {item.score:.2f}", (item.box.x1 + 4, item.box.y1 + 4)
        width, height = font.getmask(text).size  # textbbox fails with Pillow 9.0 and this font
        pen.rectangle((*corner, corner[0] + width + 4, corner[1] + height + 6), fill=(255, 64, 0))
        pen.text((corner[0] + 2, corner[1] + 1), text, fill=(255, 255, 255), font=font)
    image.save(target)


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    app = shell.App("Find objects.", sources, "detections.json", _add_options, _read, _answer, _watch)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
