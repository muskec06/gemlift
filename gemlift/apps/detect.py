# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Find objects in images, a video or what a camera sees, on the board. Installed by `gemlift package`."""

import argparse
import importlib
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from gemlift.apps import shell, video
from gemlift.apps.count import Area, Counts, parse_area
from gemlift.apps.send import Sender
from gemlift.apps.track import WEAK_SCORE, Tracker
from gemlift.boxes import Found, Point
from gemlift.preprocess import open_upright
from gemlift.tiles import Tiles, parse_tiles, read_tiles

COUNTS = "counts.json"
SURE_POINT = 0.5
"""Points below are not drawn: mostly guesses for hidden or cut off parts."""
T = TypeVar("T")


def _said(parse: "Callable[[str], T]") -> "Callable[[str], T]":
    """argparse hides the message of a ValueError."""

    def parsed(text: str) -> T:
        try:
            return parse(text)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from exc

    return parsed


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--draw", action="store_true", help="also save copies of the images with the boxes")
    parser.add_argument("--min-score", type=float, default=0.3, help="leave out boxes below this, default: 0.3")
    parser.add_argument(
        "--tiles",
        type=_said(parse_tiles),
        metavar="2x1",
        help="cut images into tiles, for small objects; slower",
    )
    parser.add_argument("--only", action="append", default=[], metavar="CLASS", help="leave out other classes; repeat")
    parser.add_argument("--track", action="store_true", help="video: number the objects, from frame to frame")
    parser.add_argument(
        "--count",
        type=_said(parse_area),
        action="append",
        default=[],
        metavar="NAME=x,y,x,y",
        help="video: count objects over this line, or in this zone (more points); shares of the image, 0 to 1; repeat",
    )
    parser.add_argument("--send", metavar="HOST:PORT", help="with --count: each event as JSON over UDP, local network")
    parser.add_argument("--web", type=int, metavar="PORT", help="show a video or camera in the browser, for everyone")
    parser.add_argument("--seconds", type=float, help="stop a video or camera after this time")


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    if options.draw:
        raise ValueError("--draw is for images; watch a video with --web 8080")
    names: list[str] = settings["classes"]
    areas: list[Area] = options.count
    if options.send and not areas:
        raise ValueError("--send needs --count: only lines and zones make events")
    counts = Counts(areas)
    sender = Sender(options.send) if options.send else None
    tracker = Tracker(options.min_score) if options.track or areas else None
    weakest = min(options.min_score, WEAK_SCORE) if tracker else options.min_score

    def read(outputs: "list[Any]", size: "tuple[int, int]") -> "dict[str, Any]":
        found = _read(outputs, size, record, settings, options, weakest)
        if tracker is None:
            return {"objects": [_as_json(item, settings) for item in found]}
        tracked = tracker.update(found)
        fields: dict[str, Any] = {"objects": [{**_as_json(item, settings), "id": number} for item, number in tracked]}
        if areas:
            classes = [class_name(item.box.label, names) for item, _ in tracked]
            fields["events"] = counts.update(tracked, classes, size, tracker.numbers())
        if sender is not None:
            for event in fields["events"]:
                sender.send({"model": record["name"], "time": round(time.time(), 3), **event})
        return fields

    def shown() -> "dict[str, Any]":
        totals = counts.totals()
        lines = {"areas": [{"points": a.points, "text": f"{a.name}: {_totals_text(totals[a.name])}"} for a in areas]}
        return {**lines, "lines": settings["lines"], "sure_point": SURE_POINT}

    try:
        done = video.watch(str(options.images), record, options, read, say, shown, _tiles(settings, options))
    finally:
        if sender:
            sender.close()
    lines = [f"{done.frames} frames, {done.per_second:.1f} per second"]
    if sender and sender.failed:
        lines.append(f"{sender.failed} events could not be sent to {options.send}")
    if areas:
        totals = counts.totals()
        path = options.out / COUNTS
        path.write_text(json.dumps(totals, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        lines += [f"{area.name}: {_totals_text(totals[area.name])}" for area in areas] + [f"written: {path}"]
    return "\n".join([*lines, f"written: {options.out / video.RESULT}", ""])


def _totals_text(ways: "dict[str, dict[str, int]]") -> str:
    """left 2 person, 1 car; right 0"""
    parts = {way: ", ".join(f"{count} {name}" for name, count in counted.items()) for way, counted in ways.items()}
    return "; ".join(f"{way} {text or 0}" for way, text in parts.items())


def _read(
    outputs: Any,
    size: "tuple[int, int]",
    record: "dict[str, Any]",
    settings: shell.Settings,
    options: argparse.Namespace,
    min_score: "float | None" = None,
) -> "list[Found]":
    tiles, least = _tiles(settings, options), options.min_score if min_score is None else min_score
    names: list[str] = settings["classes"]
    if unknown := sorted(set(options.only) - set(names)):
        raise ValueError(f"the model does not know {', '.join(unknown)}; it knows {', '.join(names)}")
    found = read_tiles(settings["format"], outputs, size, record, settings["nms_iou"], tiles, least)
    return [item for item in found if not options.only or class_name(item.box.label, names) in options.only]


def _tiles(settings: shell.Settings, options: argparse.Namespace) -> Tiles:
    columns, rows = settings["tiles"]
    return options.tiles or (columns, rows)


def _answer(path: Path, found: "list[Found]", settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    names: list[str] = settings["classes"]
    if options.draw:
        draw(path, found, settings, options.out / f"{path.stem}.boxes{path.suffix}")
    return shell.Answer({"objects": [_as_json(item, settings) for item in found]}, answer_text(found, names))


def answer_text(found: "list[Found]", names: "list[str]") -> str:
    return ", ".join(f"{class_name(item.box.label, names)} {item.score:.2f}" for item in found) or "nothing"


def class_name(label: int, names: "list[str]") -> str:
    return names[label] if label < len(names) else f"class {label}"


def _as_json(item: Found, settings: shell.Settings) -> "dict[str, Any]":
    box = [round(value, 1) for value in item.box[:4]]
    entry = {"class": class_name(item.box.label, settings["classes"]), "score": round(item.score, 3), "box": box}
    if not item.points:
        return entry
    points = {name: [round(x, 1), round(y, 1), round(score, 3)] for name, (x, y, score) in _named(item, settings)}
    return {**entry, "points": points}


def _named(item: Found, settings: shell.Settings) -> "list[tuple[str, Point]]":
    names: list[str] = settings["points"]
    if len(names) != len(item.points):
        raise ValueError(f"the model gives {len(item.points)} points, the manifest names {len(names)}")
    return list(zip(names, item.points, strict=True))


def draw(path: Path, found: "list[Found]", settings: shell.Settings, target: Path) -> None:
    """`settings`: the manifest's detection section."""
    names: list[str] = settings["classes"]
    drawing: Any = importlib.import_module("PIL.ImageDraw")
    image = open_upright(str(path)).convert("RGB")
    pen, font = drawing.Draw(image), importlib.import_module("PIL.ImageFont").load_default()
    for item in found:
        sure = {name: point for name, point in _named(item, settings) if point.score >= SURE_POINT}
        for one, other in settings["lines"]:
            if one in sure and other in sure:
                pen.line((*sure[one][:2], *sure[other][:2]), fill=(0, 200, 255), width=3)
        for x, y, _ in sure.values():
            pen.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(255, 255, 0))
        pen.rectangle(item.box[:4], outline=(255, 64, 0), width=3)
        text, corner = f"{class_name(item.box.label, names)} {item.score:.2f}", (item.box.x1 + 4, item.box.y1 + 4)
        width, height = font.getmask(text).size  # textbbox fails with Pillow 9.0 and this font
        pen.rectangle((*corner, corner[0] + width + 4, corner[1] + height + 6), fill=(255, 64, 0))
        pen.text((corner[0] + 2, corner[1] + 1), text, fill=(255, 255, 255), font=font)
    image.save(target)


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    app = shell.App("Find objects.", sources, "detections.json", _add_options, _read, _answer, _watch, _tiles)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
