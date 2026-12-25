# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Say which images look different from good ones, on the board. Installed by `gemlift package`."""

import argparse
import sys
from pathlib import Path
from typing import Any

from gemlift import oddness
from gemlift.apps import shell

GOOD = "good.npz"


def _add_options(parser: argparse.ArgumentParser) -> None:
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--learn", action="store_true", help=f"the images show good parts: write {GOOD} into --out")
    what.add_argument("--good", type=Path, metavar="FILE", help=f"compare the images with this {GOOD}")


def _read(outputs: Any, _: Any, record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace) -> Any:
    return oddness.describe(outputs[0])


def _judge(
    rows: "list[Any]", record: "dict[str, Any]", settings: shell.Settings, options: argparse.Namespace
) -> "tuple[list[float], str]":
    if options.good:
        good = oddness.load(options.good, record["key"])
        return [good.oddness(row) for row in rows], ""
    good, own = oddness.learn(rows, settings["false_alarms"])
    good.save(options.out / GOOD, record["key"])
    return own, f"learned from {len(rows)} photos: {options.out / GOOD}\n"


def _answer(path: Path, value: float, settings: shell.Settings, options: argparse.Namespace) -> shell.Answer:
    return shell.Answer({"odd": value > 1, "oddness": round(value, 3)}, answer_text(value))


def answer_text(value: float) -> str:
    return f"{'odd' if value > 1 else 'good'} {value:.2f}"


def main(argv: "list[str] | None" = None) -> int:
    sources = "an image, or a folder of images"
    about = "Say which images look different from good ones: 1.00 is the limit."
    app = shell.App(about, sources, "odd.json", _add_options, _read, _answer, judge=_judge)
    return shell.main(app, argv)


if __name__ == "__main__":
    sys.exit(main())
