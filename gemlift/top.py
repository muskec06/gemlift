# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Accuracy of a classification model on images sorted into one folder per class."""

from collections.abc import Sequence
from pathlib import Path

from gemlift.accuracy import LabelError
from gemlift.classes import WORDNET, Guess


def folder_classes(folders: Sequence[str], label_text: str) -> dict[str, int]:
    """The class each folder stands for: its number, its name, or its WordNet number (n01440764).

    `label_text` is the label file's content, "" if there is none. Where names
    have several parts separated by commas, the first is enough if only one
    class has it.
    """
    lines = [line.strip() for line in label_text.rstrip().splitlines()]
    known: dict[str, set[int]] = {}
    for number, line in enumerate(lines):
        full = WORDNET.sub("", line, count=1)
        for name in {full, full.partition(",")[0], *([line.split()[0]] if WORDNET.match(line) else [])}:
            known.setdefault(name, set()).add(number)
    found: dict[str, int] = {}
    for folder in folders:
        numbers = known.get(folder, set())
        if len(numbers) > 1:
            raise LabelError(f"folder '{folder}': classes {sorted(numbers)} have this name; use the number")
        if not numbers and folder.isascii() and folder.isdigit():
            numbers = {int(folder)}
        if not numbers:
            raise LabelError(f"folder '{folder}': no class has this name or number")
        found[folder] = numbers.pop()
    return found


def true_classes(images: Sequence[Path], source: Path, label_text: str) -> list[int]:
    """The class of each image of the set `source`, a folder with one folder per class."""
    if not source.is_dir() or any(image.parent.parent != source for image in images):
        raise LabelError(f"{source}: accuracy of a classification model needs a folder with one folder per class")
    classes = folder_classes(sorted({image.parent.name for image in images}), label_text)
    return [classes[image.parent.name] for image in images]


def top_scores(guesses: Sequence[Sequence[Guess]], truths: Sequence[int]) -> dict[str, float]:
    """top_1 and top_5: share of images whose class is the best guess, or among the best five."""
    pairs = list(zip(guesses, truths, strict=True))
    return {
        f"top_{count}": sum(truth in [guess.label for guess in best[:count]] for best, truth in pairs) / len(pairs)
        for count in (1, 5)
    }
