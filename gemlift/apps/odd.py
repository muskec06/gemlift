# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Say which images look different from good ones, on the board. Installed by `gemlift package`."""

import argparse
import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from gemlift import oddness
from gemlift.apps import shell, video
from gemlift.preprocess import open_upright

GOOD = "good.npz"
RESULT = "odd.jsonl"


def _add_options(parser: argparse.ArgumentParser) -> None:
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--learn", action="store_true", help=f"the images show good parts: write {GOOD} into --out")
    what.add_argument("--good", type=Path, metavar="FILE", help=f"compare the images with this {GOOD}")
    parser.add_argument("--draw", action="store_true", help="also save the images, with the odd place marked")
    video.add_options(parser)


class Odd(NamedTuple):
    value: float
    place: "list[int] | None"
    """x1, y1, x2, y2 in pixels of the image: where it differs most. Only for odd ones."""


def _read(
    outputs: Any, image: Any, record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace
) -> "tuple[oddness.Seen, tuple[int, int]]":
    return oddness.describe(outputs[0]), image.size


def _judge(
    photos: "list[tuple[oddness.Seen, tuple[int, int]]]",
    record: "dict[str, Any]",
    settings: shell.Settings,
    options: argparse.Namespace,
) -> "tuple[list[Odd], str]":
    if options.good:
        good = oddness.load(options.good, record["key"])
        return [_compare(good, *photo, record) for photo in photos], ""
    good, own = oddness.learn([seen for seen, _ in photos], settings["false_alarms"])
    good.save(options.out / GOOD, record["key"])
    return [Odd(value, None) for value in own], f"learned from {len(own)} photos: {options.out / GOOD}\n"


def _compare(good: oddness.Good, seen: oddness.Seen, size: "tuple[int, int]", record: "dict[str, Any]") -> Odd:
    value = good.oddness(seen)
    place = good.oddest_place(seen) if value > 1 else None
    return Odd(value, _on_image(place, size, record) if place else None)


def _on_image(place: oddness.Rectangle, size: "tuple[int, int]", record: "dict[str, Any]") -> "list[int]":
    height, width = record["input"]["shape"][2:]
    scales = size[0] / width, size[1] / height
    if record["preprocessing"]["resize"] == "letterbox":
        scales = max(scales), max(scales)
    x1, y1, x2, y2 = place
    pixels = x1 * width * scales[0], y1 * height * scales[1], x2 * width * scales[0], y2 * height * scales[1]
    return [min(round(value), size[index % 2]) for index, value in enumerate(pixels)]


def _answer(path: Path, odd: Odd, settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    if options.draw:
        _draw(path, odd, options.out / f"{path.stem}.odd{path.suffix}")
    return shell.Answer(_fields(odd), answer_text(odd.value))


def _draw(path: Path, odd: Odd, target: Path) -> None:
    image = open_upright(str(path)).convert("RGB")
    pen = importlib.import_module("PIL.ImageDraw").Draw(image)
    if odd.place:
        pen.rectangle(odd.place, outline=(255, 64, 0), width=max(3, min(image.size) // 150))
    image.save(target)


def _fields(odd: Odd) -> "dict[str, Any]":
    return {"odd": odd.value > 1, "oddness": round(odd.value, 3), **({"place": odd.place} if odd.place else {})}


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    if options.learn:  # frames in a row are nearly the same, so the limit would come out far too low
        raise ValueError("--learn needs a folder of photos, not a video")
    if options.draw:
        raise ValueError("--draw is for images; watch a video with --web 8080")
    good = oddness.load(options.good, record["key"])

    def read(outputs: "list[Any]", image: Any) -> "tuple[dict[str, Any], str]":
        odd = _compare(good, *_read(outputs, image, record, settings, options), record)
        return _fields(odd), answer_text(odd.value)

    return video.watch_text(record, options, say, read, RESULT)


def answer_text(value: float) -> str:
    return f"{'odd' if value > 1 else 'good'} {value:.2f}"


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    about = "Say which images look different from good ones, and where: 1.00 is the limit."
    app = shell.App(about, sources, "odd.json", _add_options, _read, _answer, _watch, judge=_judge)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
