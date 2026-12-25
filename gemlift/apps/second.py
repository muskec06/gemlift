# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""A second model that says what each found object is. `gemlift package --then` puts it into the package."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

from gemlift.apps.video import check_place, parts_of
from gemlift.boxes import Box, Found
from gemlift.classes import Guess, best_classes
from gemlift.onboard.artifact import read_record
from gemlift.onboard.run import load_runtime
from gemlift.preprocess import prepare

FOLDER = "then"
SETTINGS = "then.json"
SMALLEST = 16
"""Objects with a side below this many pixels are not asked about: any answer would be a guess."""


class Second:
    def __init__(self, package: Path, image: Any) -> None:
        """`image`: any picture, to see where the model runs."""
        folder = package / FOLDER
        self._record: dict[str, Any] = read_record(folder)
        self._settings: dict[str, Any] = json.loads((package / SETTINGS).read_text(encoding="utf-8"))
        self.name: str = self._record["name"]
        runtime = load_runtime(self._record["board"])
        self.ran_on, self._parts = check_place(runtime, folder, self._input(image), self._record)
        self._session = runtime.Session(folder, None)
        self._known: dict[int, _Asked] = {}

    def ask(self, image: Any, box: Box) -> "Guess | None":
        """The best class for what is in the box; None if it is too small."""
        guesses = self._guesses(image, box)
        return guesses[0] if guesses else None

    def ask_tracked(
        self, image: Any, objects: "Sequence[tuple[Found, int]]", alive: "set[int]"
    ) -> "list[Guess | None]":
        """Per object the class its pictures so far speak for. `alive`: numbers that may come back.

        Asked at the 1st, 2nd, 4th, 8th ... sight only: near frames say the same, and each question takes time.
        """
        self._known = {number: asked for number, asked in self._known.items() if number in alive}
        answers: list[Guess | None] = []
        for item, number in objects:
            asked = self._known.setdefault(number, _Asked({}))
            sights = asked.sights + 1
            count, sums = asked.times, asked.sums
            if sights & (sights - 1) == 0 and (guesses := self._guesses(image, item.box)):
                count += 1
                for guess in guesses:
                    sums[guess.label] = (guess.name, sums.get(guess.label, ("", 0.0))[1] + guess.probability)
            self._known[number] = _Asked(sums, count, sights)
            best = max(sums, key=lambda label: (sums[label][1], -label), default=None)
            answers.append(None if best is None else Guess(best, sums[best][0], sums[best][1] / count))
        return answers

    def _guesses(self, image: Any, box: Box) -> "list[Guess]":
        left, top = max(0, int(box.x1)), max(0, int(box.y1))
        right, bottom = min(image.width, round(box.x2)), min(image.height, round(box.y2))
        if min(right - left, bottom - top) < SMALLEST:
            return []
        outputs, milliseconds = self._session.run(self._input(image.crop((left, top, right, bottom))))
        if (ran := parts_of(milliseconds)) != self._parts:
            raise RuntimeError(f"{self.name}: {ran} accelerated parts, before it {self._parts}")
        return best_classes(outputs, self._settings["logits"], self._settings["classes"])

    def _input(self, image: Any) -> "dict[str, Any]":
        spec = self._record["input"]
        return {spec["name"]: prepare(image, spec, self._record["preprocessing"])}


class _Asked(NamedTuple):
    sums: "dict[int, tuple[str, float]]"
    """Label -> name, sum of its probabilities."""
    times: int = 0
    sights: int = 0


_opened: dict[Path, Second] = {}


def second_model(package: Path, image: Any) -> "Second | None":
    """None if the package has only one model. Opened at the first call, with this picture."""
    if package not in _opened and (package / FOLDER).is_dir():
        _opened[package] = Second(package, image)
    return _opened.get(package)
