# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Learn from a few photos what is good, or what the classes look like, on the board. Installed by `gemlift package`."""

import argparse
import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from gemlift import kinds, oddness
from gemlift.apps import shell, video
from gemlift.preprocess import open_upright

GOOD = "good.npz"
CLASSES = "classes.npz"
RESULT = "odd.jsonl"


def _add_options(parser: argparse.ArgumentParser) -> None:
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--learn", action="store_true", help=f"the images show good parts: write {GOOD} into --out")
    what.add_argument("--good", type=Path, metavar="FILE", help=f"compare the images with this {GOOD}")
    kinds_help = f"the images are in one folder per class: write {CLASSES} into --out"
    what.add_argument("--learn-classes", action="store_true", help=kinds_help)
    what.add_argument("--classes", type=Path, metavar="FILE", help=f"tell the class of the images with this {CLASSES}")
    parser.add_argument("--draw", action="store_true", help="also save the images, with the odd place marked")
    video.add_options(parser)


def _find(source: Path, options: argparse.Namespace) -> "list[Path]":
    if not options.learn_classes:
        return shell.find_images(source, options)
    folders = sorted(path for path in source.iterdir() if path.is_dir()) if source.is_dir() else []
    if len(folders) < 2:
        raise ValueError(f"{source}: --learn-classes needs a folder with one folder of photos per class")
    return [path for folder in folders for path in shell.find_images(folder, options)]


def _read(
    outputs: Any, image: Any, record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace
) -> "tuple[oddness.Seen, tuple[int, int]]":
    return oddness.describe(outputs[0]), image.size


def _judge(
    photos: "list[tuple[oddness.Seen, tuple[int, int]]]",
    record: "dict[str, Any]",
    settings: shell.Settings,
    options: argparse.Namespace,
) -> "tuple[list[shell.Answer], str]":
    if options.learn:
        good, own = oddness.learn([seen for seen, _ in photos], settings["false_alarms"])
        good.save(options.out / GOOD, record["key"])
        return [_oddness(value, None) for value in own], f"learned from {len(own)} photos: {options.out / GOOD}\n"
    if options.learn_classes:
        return _learn_classes([seen for seen, _ in photos], record, options)
    ask = _question(record, options)
    return [ask(*photo) for photo in photos], ""


def _question(
    record: "dict[str, Any]", options: argparse.Namespace
) -> "Callable[[oddness.Seen, tuple[int, int]], shell.Answer]":
    """What to ask about each photo or frame, after learning."""
    if options.classes:
        known = kinds.load(options.classes, record["key"])
        return lambda seen, _: _kind(known.tell(seen.whole))
    good = oddness.load(options.good, record["key"])

    def compare(seen: oddness.Seen, size: "tuple[int, int]") -> shell.Answer:
        value = good.oddness(seen)
        place = good.oddest_place(seen) if value > 1 else None
        return _oddness(value, _on_image(place, size, record) if place else None)

    return compare


def _learn_classes(
    photos: "list[oddness.Seen]", record: "dict[str, Any]", options: argparse.Namespace
) -> "tuple[list[shell.Answer], str]":
    classes = [path.parent.name for path in _find(options.images, options)]
    rows: dict[str, list[Any]] = {}
    for name, seen in zip(classes, photos, strict=True):
        rows.setdefault(name, []).append(seen.whole)
    known, told = kinds.learn(rows)
    known.save(options.out / CLASSES, record["key"])
    answers = [
        shell.Answer({"class": name, "told_as": other}, f"{name}{'' if other == name else f', but looks like {other}'}")
        for name, others in told.items()
        for other in others
    ]
    right = sum(name == other for name, others in told.items() for other in others)
    return answers, f"told right by the other photos: {right} of {len(photos)}; learned: {options.out / CLASSES}\n"


def _kind(kind: kinds.Kind) -> shell.Answer:
    fields = {"class": kind.name, "nearest": kind.nearest, "distance": round(kind.distance, 3)}
    text = f"{kind.nearest} {kind.distance:.2f}"
    return shell.Answer(fields, text if kind.name else f"unknown (nearest: {text})")


def _oddness(value: float, place: "list[int] | None") -> shell.Answer:
    """`place`: x1, y1, x2, y2 in pixels of the image: where it differs most."""
    fields = {"odd": value > 1, "oddness": round(value, 3), **({"place": place} if place else {})}
    return shell.Answer(fields, f"{'odd' if value > 1 else 'good'} {value:.2f}")


def _on_image(place: oddness.Rectangle, size: "tuple[int, int]", record: "dict[str, Any]") -> "list[int]":
    height, width = record["input"]["shape"][2:]
    scales = size[0] / width, size[1] / height
    if record["preprocessing"]["resize"] == "letterbox":
        scales = max(scales), max(scales)
    x1, y1, x2, y2 = place
    pixels = x1 * width * scales[0], y1 * height * scales[1], x2 * width * scales[0], y2 * height * scales[1]
    return [min(round(value), size[index % 2]) for index, value in enumerate(pixels)]


def _answer(path: Path, answer: shell.Answer, settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    if options.draw:
        _draw(path, answer.fields.get("place"), options.out / f"{path.stem}.odd{path.suffix}")
    return answer


def _draw(path: Path, place: "list[int] | None", target: Path) -> None:
    image = open_upright(str(path)).convert("RGB")
    pen = importlib.import_module("PIL.ImageDraw").Draw(image)
    if place:
        pen.rectangle(place, outline=(255, 64, 0), width=max(3, min(image.size) // 150))
    image.save(target)


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    if options.learn or options.learn_classes:  # frames in a row are nearly the same: any limit would be too low
        raise ValueError("learning needs folders of photos, not a video")
    if options.draw:
        raise ValueError("--draw is for images; watch a video with --web 8080")
    ask = _question(record, options)
    return video.watch_text(
        record, options, say, lambda outputs, image: ask(*_read(outputs, image, record, settings, options)), RESULT
    )


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    about = "Say which images look different from good ones and where, or tell classes apart. 1.00 is the limit."
    app = shell.App(about, sources, "odd.json", _add_options, _read, _answer, _watch, judge=_judge, find=_find)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
