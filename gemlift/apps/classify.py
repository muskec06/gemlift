# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Say what is on images, on the board. Installed by `gemlift package`."""

import argparse
import sys
from pathlib import Path
from typing import Any

from gemlift.apps import shell
from gemlift.classes import Guess, best_classes


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--top", type=int, default=5, help="classes per image, default: 5")


def _read(
    outputs: Any, _: "tuple[int, int]", record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace
) -> "list[Guess]":
    return best_classes(outputs[0], settings["logits"], settings["classes"], options.top)


def _answer(path: Path, guesses: "list[Guess]", settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    fields = [{"class": g.name, "label": g.label, "probability": round(g.probability, 4)} for g in guesses]
    return shell.Answer({"classes": fields}, answer_text(guesses))


def answer_text(guesses: "list[Guess]") -> str:
    """Short names: common lists give several per class, separated by commas."""
    return ", ".join(f"{guess.name.partition(',')[0]} {guess.probability:.2f}" for guess in guesses)


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, or a folder of images"
    app = shell.App("Say what is on images.", sources, "classes.json", _add_options, _read, _answer)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
