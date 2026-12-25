# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Say what is on images, on the board. Installed by `gemlift package`."""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from gemlift.apps import shell, video
from gemlift.classes import Guess, best_classes

RESULT = "classes.jsonl"


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--top", type=int, default=5, help="classes per image, default: 5")
    video.add_options(parser)


def _read(
    outputs: Any, _: Any, record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace
) -> "list[Guess]":
    return best_classes(outputs[0], settings["logits"], settings["classes"], options.top)


def _answer(path: Path, guesses: "list[Guess]", settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    return shell.Answer(_fields(guesses), answer_text(guesses))


def _fields(guesses: "list[Guess]") -> "dict[str, Any]":
    return {"classes": [{"class": g.name, "label": g.label, "probability": round(g.probability, 4)} for g in guesses]}


def _watch(
    record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace, say: "Callable[[str], object]"
) -> str:
    def read(outputs: "list[Any]", image: Any) -> "tuple[dict[str, Any], str]":
        guesses = _read(outputs, image, record, settings, options)
        return _fields(guesses), answer_text(guesses)

    return video.watch_text(record, options, say, read, RESULT)


def answer_text(guesses: "list[Guess]") -> str:
    """Short names: common lists give several per class, separated by commas."""
    return ", ".join(f"{guess.name.partition(',')[0]} {guess.probability:.2f}" for guess in guesses)


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, a folder of images, a video file or a camera such as /dev/video2"
    app = shell.App("Say what is on images.", sources, "classes.json", _add_options, _read, _answer, _watch)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
